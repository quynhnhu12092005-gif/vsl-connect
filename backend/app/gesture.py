import base64
import logging
import os
import shutil
import subprocess
import tempfile
from time import perf_counter
from pathlib import Path
from typing import Any, List, Literal

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import numpy as np
from starlette.background import BackgroundTask

# Keep auth and catalog cold starts independent of inference libraries.
def get_classifier():
    from app.ml.model import classifier
    return classifier


def _vision_modules():
    try:
        import cv2
        import mediapipe as mp
    except ImportError:
        return None, None
    return cv2, mp


router = APIRouter(prefix="/api/v1/gesture", tags=["Gesture Recognition"])
logger = logging.getLogger(__name__)
GESTURE_DEBUG = os.getenv("GESTURE_DEBUG", "false").lower() in {"1", "true", "yes", "on"}
MAX_VIDEO_BYTES = 50 * 1024 * 1024
UPLOAD_CHUNK_SIZE = 1024 * 1024
ALLOWED_VIDEO_SUFFIXES = {".mp4", ".m4v", ".webm", ".mov", ".ogv", ".ogg"}
# Ngưỡng tin cậy nhận diện: mặc định 0.50 (phù hợp với model train bằng label_smoothing=0.05)
CONFIDENCE_THRESHOLD = float(os.getenv("GESTURE_CONFIDENCE_THRESHOLD", "0.50"))
MIN_HAND_FRAMES = 6


# Display mirroring is independent of the input orientation.
ORIENTATION = os.getenv("GESTURE_ORIENTATION", "original").lower()
if ORIENTATION not in {"original", "flipped"}:
    raise ValueError("GESTURE_ORIENTATION must be original or flipped")

InputStage = Literal["sampled", "raw"]


class GesturePredictRequest(BaseModel):
    # Existing clients of /predict already supply a sampled sequence.
    input_stage: InputStage = "sampled"
    sequence: List[List[float]] = Field(min_length=1, max_length=600)


class GestureCameraFramesRequest(BaseModel):
    frames: List[str] = Field(
        ...,
        description="Danh sách các frame ảnh JPEG dạng base64 từ camera"
    )

class TopPrediction(BaseModel):
    label_id: str
    label_name: str
    confidence: float

class TopPredictionItem(BaseModel):
    label: str
    confidence: float

class GesturePredictResponse(BaseModel):
    label_id: str
    label_name: str
    confidence: float
    top_predictions: List[TopPredictionItem] = Field(default_factory=list)


def resample_sequence(frames: np.ndarray, target_len: int = 60) -> np.ndarray:
    """
    Nội suy tuyến tính (linear interpolation) co giãn chuỗi keypoints về đúng target_len (60 frames).
    - Nếu 10 <= N <= 59 frames (video ngắn 2-3s): co giãn về đúng 60 frames, giữ nguyên quỹ đạo cử chỉ,
      TUYỆT ĐỐI KHÔNG chèn zero-padding.
    - Nếu N > 60 frames: lấy mẫu đều 60 frames trải dài toàn bộ đoạn cử chỉ.
    """
    n = len(frames)
    if n == target_len:
        return frames.astype(np.float32)
    if n == 1:
        return np.tile(frames[0], (target_len, 1)).astype(np.float32)

    indices = np.linspace(0, n - 1, target_len)
    low_idx = np.floor(indices).astype(int)
    high_idx = np.ceil(indices).astype(int)
    high_idx = np.clip(high_idx, 0, n - 1)
    weights = (indices - low_idx)[:, np.newaxis]

    resampled = (1.0 - weights) * frames[low_idx] + weights * frames[high_idx]
    # At a visibility boundary use the nearest observation, never blend a hand with zeros.
    for start in (0, 63):
        hand = frames[:, start:start + 63]
        visible = np.any(hand != 0, axis=1)
        boundary = visible[low_idx] != visible[high_idx]
        resampled[boundary, start:start + 63] = hand[np.rint(indices[boundary]).astype(int)]
    return resampled.astype(np.float32)


def flip_hand_landmarks(pts: np.ndarray, centered: bool = False) -> np.ndarray:
    """Lật ngang tọa độ X cho 21 landmarks (63 floats): -x nếu đã chuẩn hóa theo tâm vai, 1.0 - x nếu ở [0..1]."""
    flipped = pts.copy()
    if np.any(flipped):
        for i in range(0, 63, 3):
            if flipped[i] != 0.0 or flipped[i + 1] != 0.0:
                flipped[i] = -flipped[i] if centered else (1.0 - flipped[i])
    return flipped


_POSE_MIRROR_PAIRS = [(1, 4), (2, 5), (3, 6), (7, 8), (9, 10), (11, 12), (13, 14), (15, 16)]


def flip_sequence_mirror(seq: np.ndarray) -> np.ndarray:
    """
    Tạo chuỗi đối xứng ngang (mirror):
    - Đảo tay Trái (0..62) <-> tay Phải (63..125) và lật tọa độ X.
    - Nếu có Pose 0..16 (177 chiều, đã chuẩn hóa theo tâm vai): lật X -> -X và đảo các cặp khớp trái/phải.
    """
    feat_dim = seq.shape[1]
    centered = feat_dim >= 177
    seq_flipped = np.zeros_like(seq)
    for t in range(len(seq)):
        left = seq[t, :63]
        right = seq[t, 63:126]
        flipped_left = flip_hand_landmarks(right, centered=centered)
        flipped_right = flip_hand_landmarks(left, centered=centered)
        if feat_dim >= 177:
            pose = seq[t, 126:177].copy().reshape(17, 3)
            if np.any(pose):
                pose[:, 0] = -pose[:, 0]
                for a, b in _POSE_MIRROR_PAIRS:
                    tmp = pose[a].copy()
                    pose[a] = pose[b]
                    pose[b] = tmp
            seq_flipped[t] = np.concatenate([flipped_left, flipped_right, pose.flatten()])
        else:
            seq_flipped[t] = np.concatenate([flipped_left, flipped_right])
    return seq_flipped


def extract_hands_from_mediapipe(results) -> tuple[np.ndarray, bool]:
    """Same MediaPipe image landmarks and reported handedness as the web client."""
    hands = np.zeros((2, 63), dtype=np.float32)
    scores = [-1.0, -1.0]
    for hand, info in zip(results.multi_hand_landmarks or (), results.multi_handedness or ()):
        if not info.classification or len(hand.landmark) != 21:
            continue
        category = info.classification[0]
        slot = {"Left": 0, "Right": 1}.get(category.label)
        if slot is None or category.score <= scores[slot]:
            continue
        points = np.array([(p.x, p.y, p.z) for p in hand.landmark], dtype=np.float32)
        if np.isfinite(points).all():
            hands[slot] = points.ravel()
            scores[slot] = category.score
    return hands.ravel(), bool(hands.any())


def extract_holistic_from_mediapipe(results) -> tuple[np.ndarray, bool]:
    """
    Trích xuất 177 đặc trưng chuẩn hóa theo tâm và độ rộng vai từ MediaPipe Holistic:
    - Slot 1 [0..62]   : Left Hand (21x3), x/y trừ tâm vai & chia độ rộng vai, z trừ wrist_z.
    - Slot 2 [63..125] : Right Hand (21x3), x/y trừ tâm vai & chia độ rộng vai, z trừ wrist_z.
    - Slot 3 [126..176]: Pose 0..16 (17x3), x/y trừ tâm vai & chia độ rộng vai, z chia độ rộng vai.
    """
    slot1 = np.zeros(63, dtype=np.float32)
    slot2 = np.zeros(63, dtype=np.float32)
    slot3 = np.zeros(51, dtype=np.float32)

    pose_lms = getattr(results, "pose_landmarks", None)
    if pose_lms and len(pose_lms.landmark) >= 17:
        l_sh = pose_lms.landmark[11]
        r_sh = pose_lms.landmark[12]
        center_x = 0.5 * (float(l_sh.x) + float(r_sh.x))
        center_y = 0.5 * (float(l_sh.y) + float(r_sh.y))
        shoulder_width = float(np.hypot(float(l_sh.x) - float(r_sh.x), float(l_sh.y) - float(r_sh.y)))
        if shoulder_width < 1e-4:
            shoulder_width = 0.25

        pose_pts = np.zeros((17, 3), dtype=np.float32)
        for idx in range(17):
            lm = pose_lms.landmark[idx]
            pose_pts[idx, 0] = (float(lm.x) - center_x) / shoulder_width
            pose_pts[idx, 1] = (float(lm.y) - center_y) / shoulder_width
            pose_pts[idx, 2] = float(lm.z) / shoulder_width
        slot3 = pose_pts.flatten()
    else:
        center_x, center_y, shoulder_width = 0.5, 0.5, 0.25

    def _encode_hand(hand_lms) -> np.ndarray:
        wrist_z = float(hand_lms.landmark[0].z)
        pts = np.zeros((21, 3), dtype=np.float32)
        for idx, p in enumerate(hand_lms.landmark):
            pts[idx, 0] = (float(p.x) - center_x) / shoulder_width
            pts[idx, 1] = (float(p.y) - center_y) / shoulder_width
            pts[idx, 2] = float(p.z) - wrist_z
        return pts.flatten()

    left_hand = getattr(results, "left_hand_landmarks", None)
    right_hand = getattr(results, "right_hand_landmarks", None)
    has_hand = bool(left_hand or right_hand)

    if left_hand:
        slot1 = _encode_hand(left_hand)
    if right_hand:
        slot2 = _encode_hand(right_hand)

    return np.concatenate([slot1, slot2, slot3]), has_hand


def extract_keypoints_from_image(image_bgr: np.ndarray, detector) -> tuple[np.ndarray, bool]:
    """
    Chuẩn hóa kích thước khung hình (resize max_w=640, giữ aspect ratio),
    chuyển chuẩn BGR -> RGB và trích xuất keypoints qua MediaPipe (Hands 126 hoặc Holistic 177).
    """
    import cv2
    h, w = image_bgr.shape[:2]
    frame = image_bgr
    if w > 640:
        new_w = 640
        new_h = int(h * (640 / w))
        frame = cv2.resize(image_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = detector.process(rgb)
    if hasattr(results, "multi_hand_landmarks"):
        return extract_hands_from_mediapipe(results)
    return extract_holistic_from_mediapipe(results)


def shared_inference_pipeline(sequence: np.ndarray, *, input_stage: InputStage) -> dict:
    """Stateless prediction. The caller declares whether temporal sampling is complete."""
    classifier = get_classifier()
    if input_stage not in ("raw", "sampled"):
        raise ValueError("Unknown input stage")
    if sequence.ndim != 2 or sequence.shape[1] != classifier.input_size or not np.isfinite(sequence).all():
        raise ValueError("Invalid landmark sequence")
    if input_stage == "sampled" and len(sequence) != classifier.seq_len:
        raise ValueError("Invalid sampled sequence length")

    empty = {"label_id": "-1", "label_name": "Không phát hiện ký hiệu",
             "confidence": 0.0, "top_predictions": []}
    observed = np.count_nonzero(np.any(sequence[:, :126] != 0, axis=1))
    if observed < (MIN_HAND_FRAMES if input_stage == "raw" else 1):
        return empty

    if input_stage == "raw":
        sequence = resample_sequence(sequence, classifier.seq_len)
    if ORIENTATION == "flipped":
        sequence = flip_sequence_mirror(sequence)
    prediction = classifier.predict(sequence)
    if (prediction["label_id"] == str(classifier.non_sign_id) or prediction["label_name"].casefold() == "non-sign"
            or prediction["confidence"] < CONFIDENCE_THRESHOLD):
        return empty
    return prediction


def extract_video_raw_sequence(video_path: Path) -> tuple[np.ndarray, int, int, dict[str, Any]]:
    """
    Đọc toàn bộ video (step = 1, không skip frame, auto-orientation),
    chuẩn hóa kích thước (max_w=640, giữ aspect ratio), chuyển BGR -> RGB,
    và trích xuất keypoints bằng MediaPipe Hands (static_image_mode=False,
    model_complexity=1, min_detection_confidence=0.5, min_tracking_confidence=0.5).
    Trả về: (raw_sequence, total_frames, valid_hand_frames, video_meta).
    """
    cv2, mp = _vision_modules()
    if cv2 is None or mp is None:
        logger.error("OpenCV hoặc MediaPipe chưa được cài đặt trong môi trường này.")
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="OpenCV và MediaPipe chưa được cài đặt trên máy chủ để xử lý video trực tiếp.",
        )

    classifier = get_classifier()
    cap = cv2.VideoCapture(str(video_path))
    if hasattr(cv2, "CAP_PROP_ORIENTATION_AUTO"):
        try:
            cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 1)
        except Exception:
            pass

    total_raw_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) if cap.isOpened() else 0
    if not cap.isOpened() or total_raw_frames <= 0:
        if cap.isOpened():
            cap.release()
        fixed_path = video_path.with_name(f"fixed_{video_path.name}")
        try:
            cmd = [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(video_path),
                "-c:v", "libx264", "-preset", "ultrafast",
                str(fixed_path)
            ]
            res = subprocess.run(cmd, capture_output=True, timeout=30)
            if res.returncode == 0 and fixed_path.is_file():
                cap = cv2.VideoCapture(str(fixed_path))
        except Exception:
            pass

    if not cap.isOpened():
        return np.zeros((0, classifier.input_size), dtype=np.float32), 0, 0, {"width": 0, "height": 0, "aspect_ratio": 1.0, "fps": 0.0}

    vid_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    vid_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    vid_fps = float(cap.get(cv2.CAP_PROP_FPS)) if cap.get(cv2.CAP_PROP_FPS) > 0 else 30.0
    aspect_ratio = (vid_w / vid_h) if vid_h > 0 else 1.0
    video_meta = {
        "width": vid_w,
        "height": vid_h,
        "aspect_ratio": aspect_ratio,
        "fps": vid_fps,
    }

    all_raw_frames: list[np.ndarray] = []
    valid_hand_frames = 0
    total_frames = 0

    try:
        detector_ctx = (
            mp.solutions.holistic.Holistic(
                static_image_mode=False,
                model_complexity=1,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            if classifier.input_size >= 177
            else mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=2,
                model_complexity=1,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
            )
        )
        with detector_ctx as detector:
            while True:
                ret, frame = cap.read()
                if not ret or frame is None:
                    break
                total_frames += 1

                frame_features, has_hand = extract_keypoints_from_image(frame, detector)
                all_raw_frames.append(frame_features)
                if has_hand:
                    valid_hand_frames += 1
    finally:
        cap.release()
        fixed_path = video_path.with_name(f"fixed_{video_path.name}")
        if fixed_path.is_file():
            try:
                fixed_path.unlink(missing_ok=True)
            except Exception:
                pass

    raw_array = np.array(all_raw_frames, dtype=np.float32) if all_raw_frames else np.zeros((0, classifier.input_size), dtype=np.float32)
    return raw_array, total_frames, valid_hand_frames, video_meta


def process_video_keypoints(video_path: Path) -> dict:
    sequence, _, _, _ = extract_video_raw_sequence(video_path)
    return shared_inference_pipeline(sequence, input_stage="raw")


def process_camera_frames(frames: list[np.ndarray], source_name: str = "Camera") -> dict[str, Any]:
    """Extract raw landmarks from BGR camera frames once."""
    classifier = get_classifier()
    cv2, mp = _vision_modules()
    if cv2 is None or mp is None or not frames:
        return {
            "label_id": "-1",
            "label_name": "Không phát hiện ký hiệu",
            "confidence": 0.0,
            "top_predictions": [],
        }

    all_frames: list[np.ndarray] = []

    detector_ctx = (
        mp.solutions.holistic.Holistic(
            static_image_mode=False,
            model_complexity=1,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        if classifier.input_size >= 177
        else mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            model_complexity=1,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
    )
    with detector_ctx as detector:
        for frame in frames:
            if frame is None or frame.size == 0:
                continue
            frame_features, _ = extract_keypoints_from_image(frame, detector)
            all_frames.append(frame_features)

    if not all_frames:
        return {
            "label_id": "-1",
            "label_name": "Không phát hiện ký hiệu",
            "confidence": 0.0,
            "top_predictions": [],
        }

    return shared_inference_pipeline(np.asarray(all_frames, dtype=np.float32), input_stage="raw")


@router.post(
    "/video/convert",
    status_code=status.HTTP_200_OK,
    summary="Chuyển video sang MP4 H.264 để nhận diện trong trình duyệt",
)
def convert_video_for_browser(video_file: UploadFile = File(...)):
    """Temporarily transcode browser-incompatible videos without persisting them."""
    suffix = Path(video_file.filename or "").suffix.lower()
    if suffix not in ALLOWED_VIDEO_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Chỉ hỗ trợ video MP4, M4V, WebM, MOV hoặc OGV.",
        )

    temporary_directory = Path(tempfile.mkdtemp(prefix="vsl-video-"))
    input_path = temporary_directory / f"source{suffix}"
    output_path = temporary_directory / "converted.mp4"

    try:
        written_bytes = 0
        with input_path.open("wb") as destination:
            while chunk := video_file.file.read(UPLOAD_CHUNK_SIZE):
                written_bytes += len(chunk)
                if written_bytes > MAX_VIDEO_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Video quá 50 MB. Hãy rút ngắn hoặc nén video rồi thử lại.",
                    )
                destination.write(chunk)

        command = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(input_path),
            "-map",
            "0:v:0",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-an",
            str(output_path),
        ]
        conversion = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if conversion.returncode != 0 or not output_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Không thể chuyển đổi video này. Hãy thử một tệp video khác.",
            )

        return FileResponse(
            output_path,
            media_type="video/mp4",
            filename="video-da-chuyen-doi.mp4",
            background=BackgroundTask(shutil.rmtree, temporary_directory, ignore_errors=True),
        )
    except subprocess.TimeoutExpired as error:
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail="Chuyển đổi video quá lâu. Hãy thử video ngắn hơn.",
        ) from error
    finally:
        video_file.file.close()
        if not output_path.is_file():
            shutil.rmtree(temporary_directory, ignore_errors=True)


def convert_126_to_177(sequence_126: np.ndarray) -> np.ndarray:
    """
    Chuyển đổi chuỗi 126 đặc trưng (tọa độ [0..1] 2 bàn tay từ frontend) sang 177 đặc trưng
    chuẩn hóa theo tâm vai giả định (center=(0.5, 0.5), shoulder_width=0.28) và Pose 0.0 (zero-masked).
    """
    out = np.zeros((len(sequence_126), 177), dtype=np.float32)
    center_x, center_y, shoulder_width = 0.5, 0.5, 0.28

    for t in range(len(sequence_126)):
        for start_col, end_col in ((0, 63), (63, 126)):
            hand = sequence_126[t, start_col:end_col]
            if np.abs(hand).sum() > 1e-4:
                pts = hand.reshape(21, 3).copy()
                wrist_z = float(pts[0, 2])
                pts[:, 0] = (pts[:, 0] - center_x) / shoulder_width
                pts[:, 1] = (pts[:, 1] - center_y) / shoulder_width
                pts[:, 2] = pts[:, 2] - wrist_z
                out[t, start_col:end_col] = pts.flatten()

    return out


@router.post(
    "/predict",
    response_model=GesturePredictResponse,
    status_code=status.HTTP_200_OK,
    summary="Nhận diện từ chuỗi landmarks thô hoặc đã lấy mẫu",
)
def predict_gesture(payload: GesturePredictRequest, response: Response):
    # 1. Kiểm tra độ dài chuỗi frames
    classifier = get_classifier()
    if payload.input_stage == "sampled" and len(payload.sequence) != classifier.seq_len:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cần đúng {classifier.seq_len} khung hình. Đã nhận: {len(payload.sequence)}"
        )

    # 2. Chuyển đổi sang numpy array và kiểm tra kích thước (hỗ trợ 126 từ frontend hoặc 177 Holistic)
    try:
        input_data = np.array(payload.sequence, dtype=np.float32)
        if input_data.ndim != 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Dữ liệu không đúng kích thước ({classifier.seq_len}, {classifier.input_size}). Nhận được: {input_data.shape}"
            )
        if not np.isfinite(input_data).all():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Dữ liệu landmarks không được chứa NaN hoặc Inf.",
            )
        if input_data.shape[1] == 126 and classifier.input_size == 177:
            input_data = convert_126_to_177(input_data)
        elif input_data.shape[1] != classifier.input_size:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Dữ liệu không đúng kích thước ({classifier.seq_len}, {classifier.input_size}). Nhận được: {input_data.shape}"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Lỗi định dạng dữ liệu: {str(e)}"
        )

    try:
        started_at = perf_counter()
        result = shared_inference_pipeline(input_data, input_stage=payload.input_stage)
        inference_ms = (perf_counter() - started_at) * 1000
        response.headers["X-Gesture-Inference-Ms"] = f"{inference_ms:.1f}"

        return result
    except Exception as e:
        logger.exception("Lỗi trong quá trình suy luận mô hình Camera")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi trong quá trình suy luận mô hình: {str(e)}"
        )


# ==============================================================================
# ENDPOINT NHẬN DIỆN CHO VIDEO UPLOAD (CHUẨN XÁC, NGUYÊN BẢN, TÁCH BIỆT HOÀN TOÀN)
# ==============================================================================
@router.post(
    "/video/predict",
    response_model=GesturePredictResponse,
    status_code=status.HTTP_200_OK,
    summary="Nhận diện cử chỉ tay từ video tải lên (chuẩn hóa 60 frames)",
)
@router.post(
    "/predict/video",
    response_model=GesturePredictResponse,
    status_code=status.HTTP_200_OK,
    summary="Nhận diện cử chỉ tay từ video tải lên (chuẩn hóa 60 frames)",
    include_in_schema=False,
)
def predict_video_gesture(
    video_file: UploadFile = File(...),
    response: Response = None,
):
    suffix = Path(video_file.filename or "").suffix.lower()
    if suffix not in ALLOWED_VIDEO_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Chỉ hỗ trợ video MP4, M4V, WebM, MOV hoặc OGV.",
        )

    temporary_directory = Path(tempfile.mkdtemp(prefix="vsl-predict-video-"))
    input_path = temporary_directory / f"source{suffix}"

    try:
        written_bytes = 0
        with input_path.open("wb") as destination:
            while chunk := video_file.file.read(UPLOAD_CHUNK_SIZE):
                written_bytes += len(chunk)
                if written_bytes > MAX_VIDEO_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Video quá 50 MB. Hãy rút ngắn hoặc nén video rồi thử lại.",
                    )
                destination.write(chunk)

        started_at = perf_counter()
        result = process_video_keypoints(input_path)

        inference_ms = (perf_counter() - started_at) * 1000
        if response is not None:
            response.headers["X-Gesture-Inference-Ms"] = f"{inference_ms:.1f}"

        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error processing uploaded video for gesture prediction")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi trong quá trình xử lý video: {str(e)}",
        )
    finally:
        video_file.file.close()
        shutil.rmtree(temporary_directory, ignore_errors=True)


# ==============================================================================
# ENDPOINT NHẬN DIỆN CHO CAMERA (FRAMES BASE64)
# ==============================================================================
@router.post(
    "/predict/frames",
    response_model=GesturePredictResponse,
    status_code=status.HTTP_200_OK,
    summary="Nhận diện cử chỉ tay từ danh sách frame ảnh webcam",
)
def predict_camera_frames(payload: GestureCameraFramesRequest, response: Response = None):
    if not payload.frames:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Danh sách frames không được rỗng.")

    started_at = perf_counter()
    import cv2
    bgr_frames: list[np.ndarray] = []
    for b64_str in payload.frames:
        try:
            raw = base64.b64decode(b64_str.split(",")[-1])
            np_arr = np.frombuffer(raw, np.uint8)
            img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            if img is not None:
                bgr_frames.append(img)
        except Exception:
            continue

    if len(bgr_frames) < MIN_HAND_FRAMES:
        if response is not None:
            response.headers["X-Gesture-Inference-Ms"] = "0.0"
        return {
            "label_id": "-1",
            "label_name": "Không phát hiện ký hiệu",
            "confidence": 0.0,
            "top_predictions": [],
        }

    result = process_camera_frames(bgr_frames, source_name="Webcam Frame-Stream")
    inference_ms = (perf_counter() - started_at) * 1000
    if response is not None:
        response.headers["X-Gesture-Inference-Ms"] = f"{inference_ms:.1f}"

    return result


# ==============================================================================
# ENDPOINT NHẬN DIỆN CHO CAMERA (VIDEO CLIP TỪ WEBCAM)
# ==============================================================================
@router.post(
    "/predict/camera-clip",
    response_model=GesturePredictResponse,
    status_code=status.HTTP_200_OK,
    summary="Nhận diện cử chỉ tay từ đoạn clip ghi hình webcam",
)
def predict_camera_clip(
    video_file: UploadFile = File(...),
    response: Response = None,
):
    import cv2
    temporary_directory = Path(tempfile.mkdtemp(prefix="vsl-camera-clip-"))
    suffix = Path(video_file.filename or "").suffix.lower() or ".webm"
    input_path = temporary_directory / f"camera_clip{suffix}"

    try:
        written_bytes = 0
        with input_path.open("wb") as destination:
            while chunk := video_file.file.read(UPLOAD_CHUNK_SIZE):
                written_bytes += len(chunk)
                if written_bytes > MAX_VIDEO_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Video quá 50 MB.",
                    )
                destination.write(chunk)

        started_at = perf_counter()
        frames: list[np.ndarray] = []
        cap = cv2.VideoCapture(str(input_path))
        if cap.isOpened():
            while True:
                ret, frame = cap.read()
                if not ret or frame is None:
                    break
                frames.append(frame)
            cap.release()

        # Nếu file WebM/video ghi từ MediaRecorder thiếu cluster header, dùng ffmpeg remux
        if len(frames) == 0:
            fixed_path = input_path.with_name("fixed_clip.mp4")
            try:
                cmd = [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(input_path),
                    "-c:v", "libx264", "-preset", "ultrafast",
                    str(fixed_path)
                ]
                res = subprocess.run(cmd, capture_output=True, timeout=15)
                if res.returncode == 0 and fixed_path.is_file():
                    cap = cv2.VideoCapture(str(fixed_path))
                    if cap.isOpened():
                        while True:
                            ret, frame = cap.read()
                            if not ret or frame is None:
                                break
                            frames.append(frame)
                        cap.release()
                    fixed_path.unlink(missing_ok=True)
            except Exception as e:
                logger.warning("Lỗi ffmpeg remux camera clip: %s", e)

        if len(frames) < MIN_HAND_FRAMES:
            if response is not None:
                response.headers["X-Gesture-Inference-Ms"] = "0.0"
            return {
                "label_id": "-1",
                "label_name": "Không phát hiện ký hiệu",
                "confidence": 0.0,
                "top_predictions": [],
            }

        result = process_camera_frames(frames, source_name="Webcam Video-Clip")
        inference_ms = (perf_counter() - started_at) * 1000
        if response is not None:
            response.headers["X-Gesture-Inference-Ms"] = f"{inference_ms:.1f}"

        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error processing camera clip")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi trong quá trình xử lý camera clip: {str(e)}",
        )
    finally:
        video_file.file.close()
        shutil.rmtree(temporary_directory, ignore_errors=True)
