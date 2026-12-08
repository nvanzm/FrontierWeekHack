/**
 * Turns the page scroll position into a focus value between 0 (top of the page: the workflow is shown at full
 * size) and 1 (scrolled `range` pixels down: the workflow is at its smallest). The value is written to the CSS
 * variable `--focus` of one element, and CSS does the rest.
 */
export class ScrollFocus {
  static readonly VARIABLE = "--focus";

  private readonly range: number;

  constructor(range = 400) {
    this.range = range;
  }

  progress(scrollY: number): number {
    return Math.min(1, Math.max(0, scrollY / Math.max(1, this.range)));
  }

  /** Starts following the window scroll for `target`; returns the function that stops it. */
  attach(target: HTMLElement, scroller: Window = window): () => void {
    let frame = 0;
    const update = () => {
      frame = 0;
      target.style.setProperty(ScrollFocus.VARIABLE, this.progress(scroller.scrollY).toFixed(3));
    };
    const onScroll = () => {
      if (!frame) frame = scroller.requestAnimationFrame(update);
    };
    update();
    scroller.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      scroller.removeEventListener("scroll", onScroll);
      if (frame) scroller.cancelAnimationFrame(frame);
      target.style.removeProperty(ScrollFocus.VARIABLE);
    };
  }
}
