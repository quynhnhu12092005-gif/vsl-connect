import { useCallback, useEffect, useRef, useState, type RefObject } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { QRCodeCanvas } from 'qrcode.react';
import { Icon } from '../../components/ui/Icon';
import { ApiError, apiRequest } from '../../services/adminApi';
import { RoomCall, type PeerView } from './RoomCall';
import { RoomCaptions, type CaptionLine } from './RoomCaptions';
import type { RoomCaption } from './captions';
import { closeRoomPip, inRoomPip, openRoomPip, roomPipEvents, roomPipVideo } from './roomPictureInPicture';
import { ROOMS_PATH, cancelAdmission, decideAdmission, getAdmission, joinRoom, leaveRoom, moderateRoom,
  rememberRoomReturn, roomClientId, roomInvite, roomPath, setRoomLock,
  type AdmissionStatus, type MediaFlags, type ModerationAction, type Participant, type RoomState } from './roomApi';
import { useRoomSession } from './useRoomSession';
import './rooms.css';

const initialFlags: MediaFlags = { camera_on: false, microphone_on: false, hand_raised: false };

function VideoTile({ participant, stream, status, own, pinned, onPin, ownVideo, minimized, miniVisible, subtitle }: {
  participant: Participant; stream?: MediaStream; status: RTCPeerConnectionState | 'self';
  own: boolean; pinned: boolean; onPin: () => void;
  ownVideo?: RefObject<HTMLVideoElement>;
  minimized: boolean;
  miniVisible: boolean;
  subtitle?: { name: string; text: string };
}) {
  const internalVideo = useRef<HTMLVideoElement>(null);
  const video = ownVideo ?? internalVideo;
  const tile = useRef<HTMLElement>(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [blocked, setBlocked] = useState(false);
  useEffect(() => {
    const element = video.current;
    if (!element) return;
    element.srcObject = stream ?? null;
    if (stream) void element.play().then(() => setBlocked(false)).catch(() => setBlocked(true));
    return () => {
      void closeRoomPip(element).catch(() => undefined);
      element.srcObject = null;
    };
  }, [stream, video]);
  useEffect(() => {
    if (!participant.camera_on && video.current) void closeRoomPip(video.current).catch(() => undefined);
  }, [participant.camera_on, video]);
  useEffect(() => {
    const element = tile.current;
    function syncFullscreen() { setFullscreen(document.fullscreenElement === element); }
    document.addEventListener('fullscreenchange', syncFullscreen);
    return () => document.removeEventListener('fullscreenchange', syncFullscreen);
  }, []);
  useEffect(() => {
    if (!minimized) return;
    setExpanded(false);
    if (document.fullscreenElement === tile.current) void document.exitFullscreen().catch(() => undefined);
  }, [minimized]);
  useEffect(() => {
    if (!expanded) return;
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape') setExpanded(false);
    }
    window.addEventListener('keydown', escape);
    return () => window.removeEventListener('keydown', escape);
  }, [expanded]);

  async function toggleFullscreen() {
    if (expanded) { setExpanded(false); return; }
    if (fullscreen) { await document.exitFullscreen().catch(() => undefined); return; }
    try {
      if (tile.current?.requestFullscreen) { await tile.current.requestFullscreen(); return; }
    } catch { /* Keep captions visible in the in-page fallback. */ }
    setExpanded(true);
  }
  const connected = own || status === 'connected';
  const connectionLabel = own ? 'Bạn' : status === 'failed' ? 'Chưa kết nối được' : status === 'disconnected' ? 'Kết nối gián đoạn' : connected ? 'Đã kết nối' : 'Đang kết nối…';
  const enlarged = fullscreen || expanded;
  return <article ref={tile} data-mini-visible={miniVisible} className={`room-video-tile${pinned ? ' pinned' : ''}${participant.hand_raised ? ' raised' : ''}${expanded ? ' room-video-expanded' : ''}`} aria-label={`${participant.display_name}${own ? ' (Bạn)' : ''}`}>
    <video ref={video} autoPlay playsInline muted={own || participant.microphone_locked}
      data-room-pip={!own && participant.camera_on ? '' : undefined} disablePictureInPicture={own || !participant.camera_on}
      className={`${own ? 'mirror ' : ''}${!participant.camera_on ? 'camera-hidden' : ''}`} aria-label={`Video của ${participant.display_name}`} />
    {!participant.camera_on && <div className="room-video-placeholder">
      {participant.avatar_url ? <img src={participant.avatar_url} alt="" /> : <span>{participant.display_name.trim().charAt(0).toUpperCase()}</span>}
      <p>{own ? 'Camera của bạn đang tắt' : 'Camera đang tắt'}</p>
    </div>}
    <div className="room-tile-top"><span className={`room-connection-badge ${connected ? 'connected' : ''}`}><span />{connectionLabel}</span>
      {participant.hand_raised && <span className="room-raised-badge"><Icon name="front_hand" /> Đang giơ tay</span>}</div>
    <div className="room-tile-bottom"><span className="room-tile-name">{participant.display_name}{own && ' (Bạn)'}</span>
      <div><span title={participant.microphone_on ? 'Micro đang bật' : 'Micro đang tắt'}><Icon name={participant.microphone_on ? 'mic' : 'mic_off'} /></span>
        <button type="button" title={pinned ? 'Bỏ ghim khung hình' : 'Ghim khung hình'} aria-label={`${pinned ? 'Bỏ ghim' : 'Ghim'} ${participant.display_name}`} aria-pressed={pinned} onClick={onPin}><Icon name="push_pin" /></button>
        <button type="button" title={enlarged ? 'Thoát toàn màn hình' : 'Toàn màn hình'} aria-label={enlarged ? 'Thoát toàn màn hình' : `Xem ${participant.display_name} toàn màn hình`} onClick={() => void toggleFullscreen()}><Icon name={enlarged ? 'fullscreen_exit' : 'fullscreen'} /></button>
      </div>
    </div>
    {(enlarged || (minimized && miniVisible)) && subtitle && (
      <div className="room-video-subtitle" role={minimized ? 'status' : undefined}>
        <span>{subtitle.name}</span><p>{subtitle.text}</p>
      </div>
    )}
    {blocked && stream && !own && <button className="room-play-button" onClick={() => { void video.current?.play().then(() => setBlocked(false)).catch(() => undefined); }}><Icon name="play_arrow" /> Nhấn để phát video/âm thanh</button>}
  </article>;
}

export function MeetingRoomPage({ code, minimized, onJoined, onEnded }: {
  code: string | null;
  minimized: boolean;
  onJoined: (code: string) => void;
  onEnded: (code: string, reason: string) => void;
}) {
  const { session, loading, error: sessionError, retry } = useRoomSession();
  const navigate = useNavigate();
  const [snapshot, setSnapshot] = useState<RoomState | null>(null);
  const [peers, setPeers] = useState<PeerView[]>([]);
  const [localStream, setLocalStream] = useState<MediaStream>();
  const [flags, setFlags] = useState<MediaFlags>(initialFlags);
  const [camera, setCamera] = useState(false);
  const [microphone, setMicrophone] = useState(false);
  const [busy, setBusy] = useState(false);
  const [mediaBusy, setMediaBusy] = useState(false);
  const [moderationBusy, setModerationBusy] = useState(false);
  const [sendingInvite, setSendingInvite] = useState(false);
  const [friendInvites, setFriendInvites] = useState<Record<string, 'pending' | 'accepted'>>({});
  const [admission, setAdmission] = useState<Exclude<AdmissionStatus, 'approved'> | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [reconnecting, setReconnecting] = useState(false);
  const [pinned, setPinned] = useState<string | null>(null);
  const [copied, setCopied] = useState('');
  const [pipActive, setPipActive] = useState(false);
  const [pipBusy, setPipBusy] = useState(false);
  const [speechCaptions, setSpeechCaptions] = useState(false);
  const [signCaptions, setSignCaptions] = useState(false);
  const [showCaptions, setShowCaptions] = useState(true);
  const [captions, setCaptions] = useState<CaptionLine[]>([]);
  const captionId = useRef(0);
  const ownVideo = useRef<HTMLVideoElement>(null);
  const stage = useRef<HTMLElement>(null);
  const pipVideo = useRef<HTMLVideoElement | null>(null);
  const controller = useRef<RoomCall | null>(null);
  const alive = useRef(false);
  const joining = useRef(false);
  const withdrawing = useRef(false);
  const roomGeneration = useRef(0);

  const addCaption = useCallback((senderId: string, caption: RoomCaption) => {
    const line = { ...caption, senderId, id: ++captionId.current, expires: Date.now() + 12_000 };
    setCaptions(previous => [...previous.filter(item => item.expires > Date.now()), line].slice(-3));
  }, []);
  const shareCaption = useCallback((caption: RoomCaption) => {
    const call = controller.current;
    if (!call) return;
    addCaption(call.clientId, caption);
    call.sendCaption(caption);
  }, [addCaption]);

  useEffect(() => {
    if (!captions.length) return;
    const expire = window.setTimeout(() => {
      setCaptions(lines => lines.filter(line => line.expires > Date.now()));
    }, Math.max(0, captions[0].expires - Date.now()));
    return () => window.clearTimeout(expire);
  }, [captions]);

  useEffect(() => {
    alive.current = true;
    setSnapshot(null); setPeers([]); setLocalStream(undefined); setFlags(initialFlags);
    setCamera(false); setMicrophone(false);
    setAdmission(null);
    setFriendInvites({});
    setSendingInvite(false);
    setPinned(null); setError(''); setNotice(''); setBusy(false); setReconnecting(false);
    setCaptions([]); setSpeechCaptions(false); setSignCaptions(false);
    joining.current = false;
    withdrawing.current = false;
    const hide = () => controller.current?.close('', true);
    const wake = () => controller.current?.wake();
    window.addEventListener('pagehide', hide);
    window.addEventListener('online', wake);
    document.addEventListener('visibilitychange', wake);
    return () => {
      alive.current = false;
      roomGeneration.current++;
      window.removeEventListener('pagehide', hide);
      window.removeEventListener('online', wake);
      document.removeEventListener('visibilitychange', wake);
      controller.current?.close('', true);
      controller.current = null;
    };
  }, [code]);

  const enter = useCallback(async (withCamera: boolean, withMicrophone: boolean) => {
    if (!code || !session || joining.current || withdrawing.current || controller.current) return;
    joining.current = true; setBusy(true); setError(''); setNotice('');
    const generation = roomGeneration.current;
    const clientId = roomClientId(code);
    let call: RoomCall | undefined;
    try {
      const state = await joinRoom(code, clientId, session);
      if (generation !== roomGeneration.current) {
        if (!('admission' in state)) void leaveRoom(code, clientId, session).catch(() => undefined);
        return;
      }
      if ('admission' in state) {
        setAdmission(state.admission);
        return;
      }
      setAdmission(null);
      let joined = false;
      call = new RoomCall(code, clientId, session, {
        snapshot: state => {
          if (!alive.current || controller.current !== call) return;
          setSnapshot(state);
          if (!joined) { joined = true; onJoined(code); }
        },
        peers: value => { if (alive.current && controller.current === call) setPeers(value); },
        local: (stream, value) => {
          if (!alive.current || controller.current !== call) return;
          setLocalStream(stream);
          setFlags(value);
          if (!value.microphone_on) setSpeechCaptions(false);
          if (!value.camera_on) setSignCaptions(false);
        },
        caption: (senderId, caption) => {
          if (alive.current && controller.current === call) addCaption(senderId, caption);
        },
        network: value => { if (alive.current && controller.current === call) setReconnecting(value); },
        notice: value => { if (alive.current && controller.current === call) setNotice(value); },
        ended: reason => {
          if (controller.current !== call) return;
          controller.current = null;
          if (alive.current) {
            setSnapshot(null); setPeers([]); setLocalStream(undefined); setFlags(initialFlags); setReconnecting(false);
            setCaptions([]); setSpeechCaptions(false); setSignCaptions(false);
            if (reason) setError(reason);
            if (joined) onEnded(code, reason);
          }
        },
      });
      controller.current = call;
      await call.start(state, withCamera, withMicrophone);
    } catch (failure) {
      call?.close();
      if (generation === roomGeneration.current) {
        setError(failure instanceof Error ? failure.message : 'Không tham gia được phòng. Hãy thử lại.');
      }
    } finally {
      if (generation === roomGeneration.current) {
        joining.current = false;
        setBusy(false);
      }
    }
  }, [addCaption, code, onEnded, onJoined, session]);

  useEffect(() => {
    if (admission !== 'pending' || !code || !session) return;
    const clientId = roomClientId(code);
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll(roomCode: string) {
      try {
        const result = await getAdmission(roomCode, clientId, controller.signal);
        if (controller.signal.aborted) return;
        if (!withdrawing.current) {
          setError('');
          if (result.admission === 'approved') {
            setAdmission(null);
            void enter(camera, microphone);
            return;
          }
          if (result.admission === 'denied') {
            setAdmission('denied');
            return;
          }
        }
      } catch (failure) {
        if (controller.signal.aborted) return;
        if (!withdrawing.current) {
          if (failure instanceof ApiError && [401, 403, 404, 410].includes(failure.status)) {
            setAdmission(null);
            setError(failure.message);
            return;
          }
          setError('Chưa kiểm tra được yêu cầu. Đang tự thử lại…');
        }
      }
      timer = setTimeout(() => void poll(roomCode), 2000);
    }
    void poll(code);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [admission, camera, code, enter, microphone, session]);

  async function withdraw() {
    if (!code || !session || busy || joining.current || withdrawing.current) return;
    const generation = roomGeneration.current;
    withdrawing.current = true;
    setBusy(true); setError('');
    try {
      await cancelAdmission(code, roomClientId(code), session);
      if (generation === roomGeneration.current) setAdmission(null);
    } catch (failure) {
      if (generation === roomGeneration.current) setError(failure instanceof Error ? failure.message : 'Không thể hủy yêu cầu.');
    } finally {
      if (generation === roomGeneration.current) {
        withdrawing.current = false;
        setBusy(false);
      }
    }
  }

  async function reviewAdmission(targetId: string, action: 'approve' | 'deny') {
    const call = controller.current;
    if (!call || !session || moderationBusy) return;
    setModerationBusy(true);
    setNotice('');
    try {
      await decideAdmission(call.code, call.clientId, session, targetId, action);
      if (controller.current === call) setSnapshot(state => state && {
        ...state, admissions: state.admissions?.filter(request => request.id !== targetId),
      });
    } catch (failure) {
      if (controller.current === call) setNotice(failure instanceof Error ? failure.message : 'Không thể xử lý yêu cầu.');
    } finally {
      if (controller.current === call) call.wake();
      if (alive.current) setModerationBusy(false);
    }
  }

  useEffect(() => {
    if (!loading && !session) controller.current?.close('Vui lòng đăng nhập lại để tham gia phòng.');
  }, [loading, session?.user.id]);

  const inCall = snapshot !== null;
  useEffect(() => {
    if (!inCall) return;
    function confirmDeparture(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = '';
    }
    window.addEventListener('beforeunload', confirmDeparture);
    return () => window.removeEventListener('beforeunload', confirmDeparture);
  }, [inCall]);
  useEffect(() => {
    if (!inCall) return;
    const element = stage.current;
    function unwatchActiveVideo() {
      roomPipEvents.forEach(event => pipVideo.current?.removeEventListener(event, updatePip));
    }
    function updatePip(event: Event) {
      const video = event.target;
      if (!(video instanceof HTMLVideoElement)) return;
      if (inRoomPip(video) && pipVideo.current !== video) {
        unwatchActiveVideo();
        pipVideo.current = video;
        roomPipEvents.forEach(name => video.addEventListener(name, updatePip));
        setPipActive(true);
      } else if (!inRoomPip(video) && pipVideo.current === video) {
        unwatchActiveVideo();
        pipVideo.current = null;
        setPipActive(false);
      }
    }
    roomPipEvents.forEach(event => element?.addEventListener(event, updatePip, true));
    let mediaSession: MediaSession | undefined;
    try {
      mediaSession = navigator.mediaSession;
      mediaSession?.setActionHandler('enterpictureinpicture' as MediaSessionAction, () => {
        const video = roomPipVideo(stage.current);
        if (video && !pipVideo.current) void openRoomPip(video).catch(() => undefined);
      });
    } catch {
      // Browsers can support the manual button without supporting automatic PiP.
      mediaSession = undefined;
    }
    return () => {
      roomPipEvents.forEach(event => element?.removeEventListener(event, updatePip, true));
      mediaSession?.setActionHandler('enterpictureinpicture' as MediaSessionAction, null);
      unwatchActiveVideo();
      if (pipVideo.current) void closeRoomPip(pipVideo.current).catch(() => undefined);
      pipVideo.current = null;
      setPipActive(false);
    };
  }, [inCall, code]);

  async function togglePip() {
    const call = controller.current;
    const activeVideo = pipVideo.current;
    const video = activeVideo ?? roomPipVideo(stage.current);
    if (!call || pipBusy) return;
    if (!video) {
      setNotice('Cần có video của một thành viên đang phát để mở cửa sổ nổi.');
      return;
    }
    setPipBusy(true);
    setNotice('');
    try {
      if (activeVideo) await closeRoomPip(activeVideo);
      else await openRoomPip(video);
      if (controller.current !== call || !video.isConnected) await closeRoomPip(video);
    } catch {
      if (controller.current === call) setNotice('Không mở được cửa sổ nổi. Hãy kiểm tra trình duyệt có hỗ trợ chế độ này cho video cuộc gọi.');
    } finally {
      if (alive.current) setPipBusy(false);
    }
  }

  async function toggle(kind: 'video' | 'audio') {
    if (!controller.current || mediaBusy) return;
    setMediaBusy(true); setNotice('');
    try { await controller.current.toggle(kind); }
    catch { setNotice('Không bật được thiết bị. Hãy cho phép camera/micro trong trình duyệt và kiểm tra thiết bị đang kết nối.'); }
    finally { if (alive.current) setMediaBusy(false); }
  }

  async function copyInvite() {
    if (!code) return;
    try { await navigator.clipboard.writeText(roomInvite(code)); setCopied('Đã sao chép link mời.'); }
    catch { setCopied('Hãy chọn và sao chép link trong ô bên dưới.'); }
  }

  async function inviteFriend(member: Participant) {
    const call = controller.current;
    if (!call || !session || sendingInvite) return;
    const generation = roomGeneration.current;
    setSendingInvite(true);
    setNotice('');
    try {
      const result = await apiRequest<{ status: 'pending' | 'accepted' }>('/friends/invite', {
        method: 'POST', csrfToken: session.csrf_token,
        body: { code: call.code, client_id: call.clientId, target_id: member.id },
      });
      if (controller.current !== call) return;
      setFriendInvites(previous => ({ ...previous, [member.id]: result.status }));
      setNotice(result.status === 'accepted' ? 'Hai bạn đã là bạn bè.' : `Đã gửi lời mời kết bạn cho ${member.display_name}.`);
    } catch (failure) {
      if (controller.current === call) setNotice(failure instanceof Error ? failure.message : 'Không thể gửi lời mời.');
    } finally {
      if (generation === roomGeneration.current) setSendingInvite(false);
    }
  }

  async function manageRoom(change: boolean | { member: Participant; action: ModerationAction }) {
    const call = controller.current;
    if (!call || !session || moderationBusy) return;
    if (typeof change !== 'boolean' && change.action === 'kick'
      && !window.confirm(`Mời ${change.member.display_name} ra khỏi phòng? Họ sẽ không thể vào lại phòng này.`)) return;
    setModerationBusy(true);
    setNotice('');
    try {
      if (typeof change === 'boolean') {
        await setRoomLock(call.code, call.clientId, session, change);
      } else {
        await moderateRoom(call.code, call.clientId, session, change.member.id, change.action);
      }
    } catch (failure) {
      if (controller.current === call) setNotice(failure instanceof Error ? failure.message : 'Không thể cập nhật phòng. Hãy thử lại.');
    } finally {
      if (controller.current === call) call.wake();
      if (alive.current) setModerationBusy(false);
    }
  }

  function leave() {
    controller.current?.close();
    if (!minimized) navigate(ROOMS_PATH);
  }

  if (!code) return <div className="room-page"><div className="rooms-empty"><Icon name="link_off" /><h1>Link phòng không hợp lệ</h1><p>Kiểm tra lại lời mời hoặc nhập mã tại danh sách phòng.</p><Link className="rooms-button primary" to={ROOMS_PATH}>Về danh sách phòng</Link></div></div>;

  const participants = snapshot?.participants ?? [];
  const self = participants.find(member => member.id === snapshot?.self_id);
  const captionAudio = flags.microphone_on ? localStream?.getAudioTracks()[0] : undefined;
  const captionVideo = flags.camera_on && !reconnecting ? localStream?.getVideoTracks()[0] : undefined;
  const visiblePinned = participants.some(member => member.id === pinned) ? pinned : null;
  const miniParticipant = visiblePinned ?? participants.find(member => member.id !== snapshot?.self_id && member.camera_on)?.id
    ?? (flags.camera_on ? snapshot?.self_id : participants.find(member => member.id !== snapshot?.self_id)?.id) ?? snapshot?.self_id;
  const latestCaption = showCaptions ? [...captions].reverse().find(line => participants.some(member => member.id === line.senderId)) : undefined;
  const subtitle = latestCaption && {
    name: latestCaption.senderId === snapshot?.self_id ? 'Bạn' : participants.find(member => member.id === latestCaption.senderId)?.display_name ?? '',
    text: latestCaption.text,
  };
  return <div className={`room-page${minimized ? ' room-page-minimized' : ''}`}>
    {minimized && snapshot && <div className="room-mini-heading">
      <span title={snapshot.room.title}>{snapshot.room.title}</span>
      <button type="button" aria-label={flags.camera_on ? 'Tắt camera' : 'Bật camera'} aria-pressed={flags.camera_on}
        disabled={busy || mediaBusy} onClick={() => void toggle('video')}><Icon name={flags.camera_on ? 'videocam' : 'videocam_off'} /></button>
      <button type="button" aria-label={self?.microphone_locked ? 'Micro đã khóa' : flags.microphone_on ? 'Tắt micro' : 'Bật micro'}
        aria-pressed={flags.microphone_on} disabled={busy || mediaBusy || self?.microphone_locked}
        onClick={() => void toggle('audio')}><Icon name={flags.microphone_on ? 'mic' : 'mic_off'} /></button>
      <Link to={roomPath(code)} aria-label="Mở lại phòng gọi" title="Mở lại phòng gọi"><Icon name="open_in_full" /></Link>
      <button type="button" onClick={leave} aria-label="Rời phòng" title="Rời phòng"><Icon name="call_end" /></button>
    </div>}
    <header className="room-page-heading"><div><Link to={ROOMS_PATH} className="room-back"><Icon name="arrow_back" /> Danh sách phòng</Link>
      <h1>{snapshot?.room.title ?? 'Cùng nhau kết nối'}</h1>
      <p>{snapshot ? <><span className="rooms-live-dot" /> {participants.length}/6 người · {snapshot.room.visibility === 'private' ? 'Phòng riêng tư' : 'Phòng công khai'}{snapshot.room.is_locked && ' · Đã khóa tham gia'}</> : 'Tham gia cuộc gọi và giao tiếp bằng ký hiệu cùng bạn bè.'}</p></div>
      <div className="room-heading-actions">
        {inCall && <button type="button" className="rooms-button secondary" disabled={pipBusy} onClick={() => void togglePip()}>
          <Icon name="picture_in_picture_alt" />{pipActive ? 'Đóng cửa sổ nổi' : 'Thu nhỏ video'}
        </button>}
        <button className="rooms-button secondary" onClick={copyInvite}><Icon name="link" /> Sao chép link mời</button>
      </div></header>
    {copied && <p className="rooms-note" role="status">{copied}</p>}
    {error && <div className="rooms-alert" role="alert"><Icon name="error_outline" />{error}</div>}
    {notice && <div className="rooms-alert notice" role="status"><Icon name="info" />{notice}</div>}
    {!snapshot && loading ? <p className="rooms-note" role="status">Đang kiểm tra tài khoản…</p> : !snapshot && sessionError ?
      <div className="rooms-alert" role="alert">{sessionError}<button onClick={retry}>Thử lại</button></div> : !snapshot && !session ?
      <div className="room-prejoin"><span className="rooms-card-icon"><Icon name="lock" /></span><h2>Đăng nhập để gặp mọi người</h2><p>Lời mời sẽ được giữ lại để bạn quay về phòng sau khi đăng nhập.</p><Link className="rooms-button primary" to="/dang-nhap" onClick={() => rememberRoomReturn(code)}>Đăng nhập <Icon name="arrow_forward" /></Link></div> : !snapshot ?
      <div className="room-prejoin"><span className="rooms-card-icon"><Icon name="video_call" /></span><h2>Sẵn sàng gặp nhau?</h2>
        <p>Camera và micro chỉ được truy cập khi bạn đã được vào phòng. Phòng riêng tư cần trưởng phòng duyệt trước.</p>
        <span className="room-code">{code.slice(0, 5)}-{code.slice(5)}</span>
        <div className="room-device-options"><label><input type="checkbox" checked={camera} onChange={event => setCamera(event.target.checked)} disabled={busy} /><Icon name="videocam" />Bật camera khi vào</label><label><input type="checkbox" checked={microphone} onChange={event => setMicrophone(event.target.checked)} disabled={busy} /><Icon name="mic" />Bật micro khi vào</label></div>
        {admission && <p role="status">{admission === 'pending' ? 'Đang chờ trưởng phòng duyệt yêu cầu.' : 'Trưởng phòng đã từ chối yêu cầu tham gia.'}</p>}
        {admission === 'pending' && <button type="button" className="rooms-button secondary" onClick={() => void withdraw()} disabled={busy}>Hủy yêu cầu</button>}
        {admission !== 'pending' && admission !== 'denied' && <button className="rooms-button primary" onClick={() => void enter(camera, microphone)} disabled={busy}>{busy ? 'Đang tham gia…' : 'Vào phòng'}<Icon name="arrow_forward" /></button>}
        <Link className="room-back" to={ROOMS_PATH}>Quay lại danh sách phòng</Link>
      </div> : <>
      {reconnecting && <div className="rooms-alert notice" role="status"><Icon name="sync" />Kết nối đang gián đoạn. Đang tự kết nối lại; bạn không cần rời phòng.</div>}
      <div className="room-call-layout">
      <section ref={stage} aria-label="Video thành viên" className={`room-stage${visiblePinned ? ' has-pinned' : ''}${participants.length === 1 ? ' solo' : ''}`}>
        {participants.map(member => {
          const own = member.id === snapshot.self_id;
          const remote = peers.find(peer => peer.id === member.id);
          const participant = own ? { ...member, ...flags } : member;
          return <VideoTile key={member.id} participant={participant} stream={own ? localStream : remote?.stream}
            status={own ? 'self' : remote?.status ?? 'new'} own={own} pinned={visiblePinned === member.id}
            minimized={minimized} miniVisible={member.id === miniParticipant} subtitle={subtitle}
            ownVideo={own ? ownVideo : undefined}
            onPin={() => setPinned(previous => previous === member.id ? null : member.id)} />;
        })}
      </section>
      <RoomCaptions key={code} lines={captions} participants={participants} selfId={snapshot.self_id}
        show={showCaptions} onToggle={() => setShowCaptions(value => !value)}
        audioTrack={captionAudio} videoTrack={captionVideo} video={ownVideo} speech={speechCaptions} sign={signCaptions}
        onSpeech={() => setSpeechCaptions(value => !value)} onSign={() => setSignCaptions(value => !value)}
        onCaption={shareCaption} />
      </div>
      <footer className="room-controls" aria-label="Điều khiển cuộc gọi">
        <div><button className={`room-control${flags.camera_on ? ' on' : ''}`} onClick={() => void toggle('video')} disabled={busy || mediaBusy} aria-pressed={flags.camera_on}><Icon name={flags.camera_on ? 'videocam' : 'videocam_off'} /><span>{flags.camera_on ? 'Tắt camera' : 'Bật camera'}</span></button>
          <button className={`room-control${flags.microphone_on ? ' on' : ''}`} onClick={() => void toggle('audio')} disabled={busy || mediaBusy || self?.microphone_locked} aria-pressed={flags.microphone_on}><Icon name={flags.microphone_on ? 'mic' : 'mic_off'} /><span>{self?.microphone_locked ? 'Micro đã khóa' : flags.microphone_on ? 'Tắt micro' : 'Bật micro'}</span></button>
          <button className={`room-control${flags.hand_raised ? ' hand-on' : ''}`} onClick={() => controller.current?.raiseHand()} aria-pressed={flags.hand_raised}><Icon name="front_hand" /><span>{flags.hand_raised ? 'Hạ tay' : 'Giơ tay'}</span></button>
          <button className="room-control" onClick={() => controller.current?.reconnect()}><Icon name="sync" /><span>Kết nối lại</span></button></div>
        <button className="room-control room-leave" onClick={leave}><Icon name="call_end" /><span>Rời phòng</span></button>
      </footer>
      <aside className="room-sidebar" aria-label="Thông tin phòng"><section><h2><Icon name="groups" /> Trong phòng <span>{participants.length}/6</span></h2>
        <Link to="/ban-be" className="rooms-button secondary room-lock-button">
          <Icon name="group" />Bạn bè
        </Link>
        {self?.is_host && snapshot.room.visibility === 'private' && <div className="room-admissions">
          <h3>Phòng chờ</h3>
          <p role="status">{snapshot.admissions?.length ? `${snapshot.admissions.length} yêu cầu tham gia` : 'Chưa có yêu cầu tham gia.'}</p>
          <ul>{snapshot.admissions?.map(request => <li key={request.id}>
            <strong>{request.display_name}</strong>
            <div className="room-member-actions">
              <button type="button" className="rooms-button secondary" disabled={moderationBusy || snapshot.room.is_locked}
                aria-label={`Cho ${request.display_name} vào phòng`} onClick={() => void reviewAdmission(request.id, 'approve')}>Cho vào</button>
              <button type="button" className="rooms-button secondary" disabled={moderationBusy}
                aria-label={`Từ chối yêu cầu của ${request.display_name}`} onClick={() => void reviewAdmission(request.id, 'deny')}>Từ chối</button>
            </div>
          </li>)}</ul>
        </div>}
        {self?.is_host && <button type="button" className="rooms-button secondary room-lock-button" disabled={moderationBusy} onClick={() => void manageRoom(!snapshot.room.is_locked)}>
          <Icon name={snapshot.room.is_locked ? 'lock_open' : 'lock'} />{snapshot.room.is_locked ? 'Mở khóa tham gia' : 'Khóa người mới tham gia'}
        </button>}
        <ul>{participants.map(member => <li key={member.id}>
          <button type="button" className="room-member-pin" onClick={() => setPinned(previous => previous === member.id ? null : member.id)} aria-label={`Ghim video ${member.display_name}`} aria-pressed={pinned === member.id}>
            <span className="room-member-avatar">{member.display_name.trim().charAt(0).toUpperCase()}</span>
            <span>{member.display_name}<small>{member.id === snapshot.self_id && 'Bạn · '}{member.is_host ? 'Trưởng phòng' : 'Thành viên'}{member.microphone_locked && ' · Micro đã khóa'}</small></span>
            {(member.id === snapshot.self_id ? flags.hand_raised : member.hand_raised) && <Icon name="front_hand" className="room-hand-icon" />}
          </button>
          {member.id !== snapshot.self_id && <div className="room-member-actions">
            {friendInvites[member.id] === 'accepted' ?
              <Link to="/ban-be" className="rooms-button secondary">Nhắn tin</Link> :
              <button type="button" className="rooms-button secondary" disabled={sendingInvite || friendInvites[member.id] === 'pending'}
                aria-label={friendInvites[member.id] === 'pending' ? `Đã gửi lời mời cho ${member.display_name}` : `Kết bạn với ${member.display_name}`}
                onClick={() => void inviteFriend(member)}>{friendInvites[member.id] === 'pending' ? 'Đã gửi lời mời' : 'Kết bạn'}</button>}
          </div>}
          {self?.is_host && member.id !== snapshot.self_id && <div className="room-member-actions">
            <button type="button" className="rooms-button secondary" disabled={moderationBusy}
              aria-label={`${member.microphone_locked ? 'Cho phép bật micro cho' : 'Tắt và khóa micro của'} ${member.display_name}`}
              onClick={() => void manageRoom({ member, action: member.microphone_locked ? 'allow_microphone' : 'mute' })}>
              <Icon name={member.microphone_locked ? 'lock_open' : 'mic_off'} />{member.microphone_locked ? 'Cho phép bật mic' : 'Tắt và khóa mic'}
            </button>
            <button type="button" className="rooms-button secondary room-kick-button" disabled={moderationBusy} aria-label={`Mời ${member.display_name} ra khỏi phòng`}
              onClick={() => void manageRoom({ member, action: 'kick' })}>Mời ra</button>
          </div>}
        </li>)}</ul>
      </section><section className="room-invite-panel"><h2><Icon name={snapshot.room.visibility === 'private' ? 'lock' : 'public'} /> Lời mời của bạn</h2><label>Mã phòng<span className="room-code">{code.slice(0, 5)}-{code.slice(5)}</span></label>
        <figure className="room-invite-qr">
          <QRCodeCanvas value={roomInvite(code)} size={172} marginSize={4} level="M" role="img" aria-label="Mã QR của link mời vào phòng" />
          <figcaption>Quét bằng camera điện thoại để mở phòng.</figcaption>
        </figure>
        <label>Link tham gia<input readOnly value={roomInvite(code)} onFocus={event => event.target.select()} /></label><button className="rooms-button secondary" onClick={copyInvite}><Icon name="content_copy" /> Sao chép link</button>
        <p>{snapshot.room.visibility === 'private' ? 'Phòng không xuất hiện trong danh sách công khai. Người có mã hoặc link có thể gửi yêu cầu để trưởng phòng duyệt.' : 'Mọi người đã đăng nhập có thể tìm thấy phòng này.'}</p>
      </section></aside>
      <p className="room-lifecycle-note">Phòng tự kết thúc khi người cuối rời đi. Phiên mất kết nối sẽ hết hạn sau khoảng 90 giây.</p>
    </>}
  </div>;
}
