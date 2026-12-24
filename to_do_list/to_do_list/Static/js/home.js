document.querySelector('.start-btn').addEventListener('click', () => {
    const section = document.getElementById('task');
    section.scrollIntoView();
    section.querySelector('input[name="title"]').focus({ preventScroll: true });
});

(() => {
    const phones = document.querySelector('.phones');
    const left = phones.querySelector('.left-card');
    const start = phones.querySelector('.start-btn');
    const open = left.querySelector('.image-text');
    const demo = document.getElementById('phone-demo');
    const back = demo.querySelector('.demo-back');
    const progress = demo.querySelector('progress');

    function bringForward(showLeft) {
        phones.classList.toggle('left-front', showLeft);
    }

    function showDemo(visible) {
        left.classList.toggle('is-open', visible);
        open.inert = visible;
        open.setAttribute('aria-expanded', String(visible));
        demo.inert = !visible;
        (visible ? back : open).focus({ preventScroll: true });
    }

    open.addEventListener('click', () => showDemo(true));
    back.addEventListener('click', () => showDemo(false));
    demo.addEventListener('keydown', event => {
        if (event.key === 'Escape') showDemo(false);
    });
    demo.addEventListener('change', () => {
        progress.value = demo.querySelectorAll('input:checked').length;
        demo.querySelector('output').value = progress.value + ' of ' + progress.max + ' done';
    });

    phones.addEventListener('focusin', event => bringForward(left.contains(event.target)));
    phones.addEventListener('keydown', event => {
        if (event.key === 'ArrowLeft') (demo.inert ? open : back).focus();
        if (event.key === 'ArrowRight') start.focus();
    });
    phones.addEventListener('pointerleave', event => {
        if (event.pointerType === 'mouse') bringForward(left.contains(document.activeElement) || !demo.inert);
    });

    // Allow a horizontal swipe to change the front phone without activating a control.
    let touch;
    let swiped = false;
    phones.addEventListener('pointerdown', event => {
        swiped = false;
        if (event.pointerType === 'touch' && event.isPrimary) touch = event.clientX;
    });
    phones.addEventListener('pointermove', event => {
        if (touch === undefined || !event.isPrimary) return;
        const distance = event.clientX - touch;
        if (Math.abs(distance) > 28) {
            swiped = true;
            bringForward(distance > 0);
        }
    });
    phones.addEventListener('pointerup', () => { touch = undefined; });
    phones.addEventListener('pointercancel', () => { touch = undefined; });
    phones.addEventListener('click', event => {
        if (swiped && event.detail) {
            event.preventDefault();
            event.stopPropagation();
        }
        swiped = false;
    }, true);

    for (const phone of phones.querySelectorAll('.card')) {
        function reset() {
            for (const prop of ['--pitch', '--yaw', '--light-x', '--light-y']) {
                phone.style.removeProperty(prop);
            }
        }
        phone.addEventListener('pointermove', event => {
            if (event.pointerType === 'touch' || !Todo.canAnimate()) return;
            // A small dead zone keeps a passing edge from reversing the animation.
            const halfway = phones.getBoundingClientRect().left + phones.clientWidth / 2;
            if (Math.abs(event.clientX - halfway) > phones.clientWidth * .045) {
                bringForward(event.clientX < halfway);
            }
            const bounds = phone.getBoundingClientRect();
            const x = (event.clientX - bounds.left) / bounds.width;
            const y = (event.clientY - bounds.top) / bounds.height;
            phone.style.setProperty('--pitch', (0.5 - y) * 10 + 'deg');
            phone.style.setProperty('--yaw', (x - 0.5) * 16 + 'deg');
            phone.style.setProperty('--light-x', x * 100 + '%');
            phone.style.setProperty('--light-y', y * 100 + '%');
        });
        phone.addEventListener('pointerleave', reset);
        document.addEventListener('todo:motionchange', reset);
    }
})();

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
