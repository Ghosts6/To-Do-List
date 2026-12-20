document.querySelector('.start-btn').addEventListener('click', () => {
    const section = document.getElementById('task');
    section.scrollIntoView();
    section.querySelector('input[name="title"]').focus({ preventScroll: true });
});

// The CSS illustration remains usable while the optional scene loads.
(() => {
    const host = document.querySelector('.checklist-art');
    if (!window.WebGL2RenderingContext || !window.IntersectionObserver || !window.ResizeObserver) return;

    let inView = false;
    let started = false;
    let disposed = false;
    let scene;
    const observer = new IntersectionObserver(([entry]) => {
        inView = entry.isIntersecting;
        update();
    });

    function dispose() {
        disposed = true;
        observer.disconnect();
        document.removeEventListener('visibilitychange', update);
        document.removeEventListener('todo:motionchange', update);
        scene?.dispose();
        scene = null;
    }

    async function load() {
        const canvas = document.createElement('canvas');
        const context = canvas.getContext('webgl2', {
            alpha: true, antialias: true, powerPreference: 'low-power',
            failIfMajorPerformanceCaveat: true
        });
        if (!context) return dispose();
        canvas.addEventListener('webglcontextlost', dispose, { once: true });
        const [module, three] = await Promise.all([import(host.dataset.module), import(host.dataset.three)]);
        if (disposed || context.isContextLost()) return;
        scene = module.createChecklist(three, host, canvas, context);
        update();
    }

    function update() {
        const active = inView && !document.hidden && Todo.canAnimate();
        if (scene) {
            scene.setActive(active);
        } else if (!started && active && !disposed) {
            started = true;
            load().catch(dispose);
        }
    }

    observer.observe(host);
    document.addEventListener('visibilitychange', update);
    document.addEventListener('todo:motionchange', update);
    window.addEventListener('pagehide', event => {
        if (event.persisted) scene?.setActive(false);
        else dispose();
    });
    window.addEventListener('pageshow', update);
})();
