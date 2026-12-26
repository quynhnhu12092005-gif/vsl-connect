from types import SimpleNamespace

import numpy as np
import pytest

from app import gesture
from app.ml.model import classifier


def test_normalization_keeps_small_nonzero_values():
    raw = np.zeros((60, 126), dtype=np.float32)
    raw[0, :3] = (0.4, 0, 7.9e-7)
    expected = ((raw - classifier.mean) / classifier.std).astype(np.float32)
    expected[raw == 0] = 0
    np.testing.assert_array_equal(classifier.preprocess(raw).numpy()[0], expected)
    raw[0, 0] = np.inf
    with pytest.raises(ValueError):
        classifier.preprocess(raw)


def test_stage_controls_sampling_even_with_sixty_steps(monkeypatch):
    sequence = np.zeros((60, 126), dtype=np.float32)
    sequence[2:32, 63:66] = [.21, .2, .3]
    seen = []
    sampled = []
    original = gesture.resample_sequence

    def sample(x, n):
        sampled.append(len(x))
        return original(x, n)

    def predict(x):
        seen.append(x.copy())
        return dict(label_id=str(classifier.non_sign_id), label_name="non-sign", confidence=.99)

    monkeypatch.setattr(gesture, "resample_sequence", sample)
    monkeypatch.setattr(classifier, "predict", predict)
    monkeypatch.setattr(gesture, "ORIENTATION", "original")
    for stage in ("sampled", "raw"):
        assert gesture.shared_inference_pipeline(sequence, input_stage=stage)["label_id"] == "-1"
    assert sampled == [60]
    np.testing.assert_array_equal(seen[0], sequence)
    monkeypatch.setattr(gesture, "ORIENTATION", "flipped")
    gesture.shared_inference_pipeline(sequence, input_stage="sampled")
    assert len(seen) == 3
    np.testing.assert_allclose(seen[-1][2, :3], [.79, .2, .3])
    assert not seen[-1][:, 63:].any()
    assert not seen[-1][32:].any()


def test_sampling_does_not_blend_hand_with_missing_slot():
    seq = np.zeros((2, 126), dtype=np.float32)
    seq[0, 0] = .8
    seq[:, 63] = [.2, .8]
    result = gesture.resample_sequence(seq, 4)
    np.testing.assert_allclose(result[:, 0], [.8, .8, 0, 0])
    np.testing.assert_allclose(result[:, 63], [.2, .4, .6, .8])


def test_video_uses_reported_handedness_and_xyz_not_screen_position():
    hands = [SimpleNamespace(landmark=[SimpleNamespace(x=x, y=i/21, z=-.1)
                                      for i in range(21)]) for x in (.9, .2)]
    categories = [SimpleNamespace(classification=[SimpleNamespace(label=name, score=.9)])
                  for name in ("Right", "Left")]
    for order in ([0, 1], [1, 0]):
        points, valid = gesture.extract_hands_from_mediapipe(SimpleNamespace(
            multi_hand_landmarks=[hands[i] for i in order],
            multi_handedness=[categories[i] for i in order]))
        assert valid
        np.testing.assert_allclose(points[60:66], [.2, 20/21, -.1, .9, 0, -.1])
