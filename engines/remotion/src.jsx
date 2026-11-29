import React, {useLayoutEffect, useRef} from "react";
import {
  AbsoluteFill, Audio, Composition, Sequence, registerRoot, staticFile, useCurrentFrame,
} from "remotion";
import film from "./film.json";

function Shot({shot}) {
  const frame = useCurrentFrame();
  const group = useRef(null);
  const nodes = useRef([]);
  useLayoutEffect(() => {
    nodes.current = [...group.current.querySelectorAll("[data-p1]")].map((node) => ({
      node, start: node.dataset.p0.split(/[ ,]/).map(Number),
      end: node.dataset.p1.split(/[ ,]/).map(Number),
    }));
  }, [shot]);
  useLayoutEffect(() => {
    const t = Math.max(0, Math.min(1, frame / Math.max(1, shot.frames - 1)));
    for (const {node, start, end} of nodes.current) {
      node.setAttribute("points", start.map((v, i) => v + t * (end[i] - v)).join(" "));
    }
  }, [frame, shot]);
  const caption = shot.captions.find((c) => frame >= c.start && frame < c.end);
  const fadeFrames=Math.min(Math.round(film.fps*.45),Math.max(1,Math.round(shot.frames*.3)));
  const opacity=Math.min(1,
    ["in","both"].includes(shot.fade)?frame/fadeFrames:1,
    ["out","both"].includes(shot.fade)?(shot.frames-1-frame)/fadeFrames:1);
  return <AbsoluteFill style={{backgroundColor:"#173234", overflow:"hidden"}}>
    <div ref={group} style={{position:"absolute", inset:0,opacity}} dangerouslySetInnerHTML={{__html:shot.svg}}/>
    {caption && <div style={{position:"absolute", ...(film.height>film.width?{left:"14%",right:"14%",bottom:"24%"}:{left:"10%",right:"10%",bottom:"8%"}),
      textAlign:"center", fontFamily:"Arial, sans-serif", fontSize:Math.round(Math.min(film.width,film.height)*.041),
      fontWeight:600, lineHeight:1.25, color:"#fff8e8",opacity}}>
      <span style={{backgroundColor:"#173234",boxDecorationBreak:"clone",padding:"3px 12px",borderRadius:4}}>{caption.text}</span>
    </div>}
    {shot.audio && <Audio src={staticFile(shot.audio)}/>}
  </AbsoluteFill>;
}

function Film() {
  return <AbsoluteFill>{film.shots.map((shot) =>
    <Sequence key={shot.id} name={shot.title} from={shot.start} durationInFrames={shot.frames}>
      <Shot shot={shot}/>
    </Sequence>)}</AbsoluteFill>;
}

function Root() {
  return <Composition id="Atolye" component={Film} durationInFrames={film.frames}
    width={film.width} height={film.height} fps={film.fps}/>;
}
registerRoot(Root);
