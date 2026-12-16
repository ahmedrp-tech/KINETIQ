import type { Application } from '@splinetool/runtime';

export const NEXBOT_SCENE = 'https://prod.spline.design/kZDDjO5HuC9GJUM2/scene.splinecode';
export const NEXBOT_SOURCE = 'https://community.spline.design/file/615b9422-9985-43f6-8593-d7d7bc3b0be1';
const LOAD_TIMEOUT_MS = 20_000;

/**
 * Mount the published NEXBOT scene. It is strictly presentation-only;
 * it never opens the robot API or camera. A local poster stays visible
 * until the runtime reports a successful scene load.
 */
export function mountNexbot(
  stage: HTMLDivElement,
  canvas: HTMLCanvasElement,
  loadRuntime: () => Promise<Pick<typeof import('@splinetool/runtime'), 'Application'>> = () => import('@splinetool/runtime'),
): () => void {
  let closed = false;
  let app: Application | undefined;
  let sizeObserver: ResizeObserver | undefined;
  let timeout = 0, frame = 0, fadeFrame = 0;
  const controller = new AbortController();
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  stage.dataset.scene = reducedMotion.matches ? 'still' : 'loading';

  function clear() {
    window.clearTimeout(timeout);
    window.cancelAnimationFrame(frame);
    window.cancelAnimationFrame(fadeFrame);
    sizeObserver?.disconnect();
    sizeObserver = undefined;
    controller.abort();
    if (app) {
      const instance = app;
      app = undefined;
      try { instance.dispose(); } catch { /* A lost WebGL context is already unusable. */ }
    }
  }

  function fallback() {
    if (closed) return;
    stage.dataset.scene = 'still';
    clear();
  }

  function onContextLost(event: Event) {
    event.preventDefault();
    fallback();
  }

  function size() {
    if (!app || closed || controller.signal.aborted) return;
    const { width, height } = stage.getBoundingClientRect();
    if (width >= 1 && height >= 1) {
      try { app.setSize(Math.round(width), Math.round(height)); } catch { fallback(); }
    }
  }

  function onVisibility() {
    if (!app || stage.dataset.scene !== 'ready') return;
    try {
      if (document.hidden) app.stop();
      else app.play();
    } catch { fallback(); }
  }

  function onMotionPreference() {
    if (reducedMotion.matches) fallback();
  }

  canvas.addEventListener('webglcontextlost', onContextLost);
  document.addEventListener('visibilitychange', onVisibility);
  reducedMotion.addEventListener('change', onMotionPreference);

  if (!reducedMotion.matches) {
    timeout = window.setTimeout(fallback, LOAD_TIMEOUT_MS);
    void (async () => {
      try {
        const { Application } = await loadRuntime();
        if (closed || controller.signal.aborted) return;
        app = new Application(canvas, { renderMode: 'auto' });
        await app.load(NEXBOT_SCENE, undefined, { signal: controller.signal, credentials: 'omit' });
        if (closed || controller.signal.aborted || !app) return;
        // Preserve authored head/arm/eye events; observe the entire viewport.
        app.setGlobalEvents(true);
        size();
        if (closed || controller.signal.aborted || !app) return;
        sizeObserver = new ResizeObserver(size);
        sizeObserver.observe(stage);
        // Allow the already-loaded canvas to paint before hiding the poster.
        frame = window.requestAnimationFrame(() => {
          fadeFrame = window.requestAnimationFrame(() => {
            if (closed || controller.signal.aborted || !app) return;
            window.clearTimeout(timeout);
            stage.dataset.scene = 'ready';
            onVisibility();
          });
        });
      } catch { fallback(); }
    })();
  }

  return () => {
    closed = true;
    canvas.removeEventListener('webglcontextlost', onContextLost);
    document.removeEventListener('visibilitychange', onVisibility);
    reducedMotion.removeEventListener('change', onMotionPreference);
    clear();
  };
}
