import React from 'react';
import {Composition} from 'remotion';
import {CookReel} from './CookReel';
import type {Edit} from './types';

const placeholder: Edit = {
  title: 'empty',
  fps: 60,
  width: 1080,
  height: 1920,
  durationInFrames: 60,
  whipFrames: 8,
  grade: {saturate: 1.06, contrast: 1.04, warmth: 0.06, vignette: 0.28},
  shots: [],
};

export const RemotionRoot: React.FC = () => (
  <Composition
    id="CookReel"
    component={CookReel}
    defaultProps={{edit: placeholder}}
    width={1080}
    height={1920}
    fps={60}
    durationInFrames={60}
    calculateMetadata={({props}) => ({
      durationInFrames: Math.max(1, props.edit.durationInFrames),
      fps: props.edit.fps,
      width: props.edit.width,
      height: props.edit.height,
    })}
  />
);
