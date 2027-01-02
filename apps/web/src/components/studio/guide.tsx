"use client";

import { useEffect, useRef } from "react";

const STEPS = [
  ["1. Set up", "Studio menu > Set up AI tools. Install once."],
  ["2. Write", "Describe your film on the home page, or write scenes and shots in the Script and Scenes tabs."],
  ["3. Cast", "Give each character a reference picture in Cast so they look the same in every shot."],
  ["4. Storyboard", "All images makes a picture per panel. Replace any you dislike."],
  ["5. Film", "All videos turns the pictures into shots. Use the inspector to adjust one shot and take it again."],
  ["6. Sound", "All audio creates dialogue, effects and music. Mute, solo and set the volume on the timeline."],
  ["7. Edit", "On the timeline, drag a clip to reorder it within its scene, or drag its right edge to set how long it plays. Undo reverses it."],
  ["8. Finish", "Sharpen all for 1080p, then Export film."],
];
export const KEYS = [
  ["Space or K", "Play or pause"], ["L", "Play"], ["J", "Back 5 seconds"],
  ["Left / Right", "One frame back or forward"], ["Up / Down", "Previous or next shot"],
  ["Home / End", "Start or end of film"], ["[ / ]", "Shorten or lengthen the shot by 1 second"],
  [", / .", "Move the shot earlier or later"], ["Ctrl+Z", "Undo a timeline edit"], ["?", "This guide"],
];

export function Guide({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (!ref.current?.open) ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} className="guide" onClose={onClose}>
      <h2>Making a film</h2>
      <dl>{STEPS.map(([name, text]) => <div key={name}><dt>{name}</dt><dd>{text}</dd></div>)}</dl>
      <h2>Keyboard</h2>
      <dl className="keys">{KEYS.map(([key, text]) => <div key={key}><dt><kbd>{key}</kbd></dt><dd>{text}</dd></div>)}</dl>
      <form method="dialog"><button className="primary-button">Close</button></form>
    </dialog>
  );
}
