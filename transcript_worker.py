"""Fetch timed public captions in a child process, bounded by the calling task."""
import sys

from youtube_transcript_api import YouTubeTranscriptApi


if __name__=="__main__":
    key=sys.argv[1]
    variants=list(YouTubeTranscriptApi().list(key))
    if not variants:
        raise SystemExit(1)
    chosen=min(variants,key=lambda entry:(entry.language_code not in ("en","en-US","en-GB"),entry.is_generated))
    print(f"Transcript ({chosen.language}):\nVideo: https://youtu.be/{key}")
    for entry in chosen.fetch():
        start=int(entry.start)
        print(f"[{start//60}:{start%60:02d}] {' '.join(entry.text.split())}")
