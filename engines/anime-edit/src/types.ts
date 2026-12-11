export type Camera =
  | 'push_in' | 'pull_out' | 'pan_left' | 'pan_right' | 'tilt_up' | 'tilt_down' | 'still' | 'shake';

export type Shot = {
  id: string;
  /** first frame of the shot in the video (a dissolve starts it earlier, see fadeIn) */
  from: number;
  /** frames the shot is on screen, fade included */
  dur: number;
  /** file under the public dir: a cel clip (.mp4) or a still (.png/.jpg) */
  src: string;
  kind: 'video' | 'image';
  camera: Camera;
  /** 0-1 point the camera moves toward */
  focus: [number, number];
  /** frames of dissolve at the start (0 = hard cut) */
  fadeIn: number;
  /** whip into the next shot: direction of the move, or none */
  whipOut?: 'up' | 'down' | 'left' | 'right';
  whipIn?: 'up' | 'down' | 'left' | 'right';
};

export type Edit = {
  title: string;
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  /** frames of a whip on each side of the cut (the two shots overlap this long on each side) */
  whipFrames: number;
  audio?: string;
  /** account name on every frame, inside the Reels/Shorts safe area */
  watermark?: {text: string; x: number; y: number; size: number; opacity: number};
  grade: {saturate: number; contrast: number; warmth: number; vignette: number};
  shots: Shot[];
};
