import React from 'react';
import {AbsoluteFill, Composition, Img, interpolate, registerRoot, useCurrentFrame, useVideoConfig} from 'remotion';

type Props = {image: string; width: number; height: number; frames: number; fps: number};
const defaults: Props = {image: '', width: 800, height: 800, frames: 90, fps: 30};

const Card: React.FC<Props> = ({image}) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const ramp = Math.max(1, Math.min(Math.round(fps * 0.45), Math.floor(durationInFrames / 3)));
  const opacity = interpolate(frame, [0, ramp, durationInFrames - ramp, durationInFrames - 1], [0, 1, 1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const progress = Math.min(1, frame / ramp);
  const y = 24 * Math.pow(1 - progress, 3);
  return <AbsoluteFill style={{backgroundColor: 'transparent', justifyContent: 'center', alignItems: 'center'}}>
    <Img src={image} style={{width: '90%', height: '90%', objectFit: 'contain', opacity, transform: `translateY(${y}px)`}} />
  </AbsoluteFill>;
};

const Root: React.FC = () => <Composition id="CftOverlay" component={Card} defaultProps={defaults}
  width={800} height={800} fps={30} durationInFrames={90}
  calculateMetadata={({props}) => ({width: props.width, height: props.height, fps: props.fps, durationInFrames: props.frames})} />;
registerRoot(Root);
