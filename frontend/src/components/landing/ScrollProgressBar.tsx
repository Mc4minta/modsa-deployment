export default function ScrollProgressBar({ progress }: { progress: number }) {
  return (
    <div className="landing-scroll-progress" aria-hidden="true">
      <div className="landing-scroll-progress-fill" style={{ transform: `scaleX(${progress})` }} />
    </div>
  );
}
