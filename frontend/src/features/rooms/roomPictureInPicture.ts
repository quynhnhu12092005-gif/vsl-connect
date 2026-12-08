type SafariVideo = HTMLVideoElement & {
  webkitPresentationMode?: 'inline' | 'picture-in-picture' | 'fullscreen';
  webkitSupportsPresentationMode?: (mode: 'picture-in-picture') => boolean;
  webkitSetPresentationMode?: (mode: 'inline' | 'picture-in-picture') => void;
};

export const roomPipEvents = ['enterpictureinpicture', 'leavepictureinpicture', 'webkitpresentationmodechanged'];

export function inRoomPip(video: SafariVideo) {
  return document.pictureInPictureElement === video || video.webkitPresentationMode === 'picture-in-picture';
}

export async function closeRoomPip(video: SafariVideo) {
  if (document.pictureInPictureElement === video) {
    await document.exitPictureInPicture();
  } else if (video.webkitPresentationMode === 'picture-in-picture') {
    video.webkitSetPresentationMode?.('inline');
  }
}

export async function openRoomPip(video: SafariVideo) {
  const canUseSafariMode = () => Boolean(
    video.webkitSetPresentationMode && video.webkitSupportsPresentationMode?.('picture-in-picture'),
  );
  if (document.pictureInPictureEnabled && typeof video.requestPictureInPicture === 'function') {
    try {
      await video.requestPictureInPicture();
      return;
    } catch (error) {
      if (!canUseSafariMode()) throw error;
    }
  }
  if (canUseSafariMode()) {
    video.webkitSetPresentationMode?.('picture-in-picture');
    return;
  }
  throw new Error('Trình duyệt hiện không hỗ trợ cửa sổ nổi cho video cuộc gọi.');
}

export function roomPipVideo(stage: HTMLElement | null) {
  const candidates = Array.from(stage?.querySelectorAll<HTMLVideoElement>('video[data-room-pip]') ?? []);
  const playable = candidates.filter(video => video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA && video.videoWidth > 0);
  return playable.find(video => video.closest('.pinned')) ?? playable[0];
}
