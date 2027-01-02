"use client";

import { useEffect, useState } from "react";

const BARS = 240;
const cache = new Map<string, Promise<number[]>>();

async function peaks(url: string) {
  const audio = await new OfflineAudioContext(1, 1, 22050).decodeAudioData(await (await fetch(url)).arrayBuffer());
  const samples = audio.getChannelData(0);
  const size = Math.max(1, Math.floor(samples.length / BARS));
  const result = Array.from({ length: BARS }, (_, bar) => {
    let top = 0;
    for (let i = bar * size; i < Math.min((bar + 1) * size, samples.length); i += 8) top = Math.max(top, Math.abs(samples[i]));
    return top;
  });
  const loudest = Math.max(...result, 0.001);
  return result.map((value) => value / loudest);
}

/** The shape of a sound, drawn across its clip on the timeline. */
export function Waveform({ url }: { url: string }) {
  const [values, setValues] = useState<number[]>([]);
  useEffect(() => {
    let current = true;
    if (!cache.has(url)) cache.set(url, peaks(url));
    cache.get(url)!.then((result) => current && setValues(result)).catch(() => cache.delete(url));
    return () => { current = false; };
  }, [url]);

  return (
    <svg className="waveform" viewBox={`0 0 ${BARS} 2`} preserveAspectRatio="none" aria-hidden="true">
      {values.map((v, i) => <rect key={i} x={i} y={1 - v} width={0.7} height={Math.max(v * 2, 0.04)} />)}
    </svg>
  );
}
