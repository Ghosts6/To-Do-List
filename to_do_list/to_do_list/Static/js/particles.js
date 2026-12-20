(() => {
    const layer = document.getElementById('particles-js');
    const colors = getComputedStyle(document.documentElement);
    const token = name => colors.getPropertyValue(name).trim();
    let scene;
    let loading = false;

    function start() {
        if (!window.particlesJS || scene || !Todo.canAnimate() || document.hidden) return;
        const compact = matchMedia('(max-width: 760px)').matches;
        particlesJS('particles-js', {
            particles: {
                number: { value: compact ? 28 : 64, density: { enable: true, value_area: 1100 } },
                color: { value: token('--particle-dot') },
                shape: { type: 'circle', stroke: { width: 0, color: token('--particle-stroke') } },
                opacity: { value: Number(token('--particle-opacity')), random: true },
                size: { value: 2, random: true },
                line_linked: {
                    enable: true, distance: 150, color: token('--particle-line'),
                    opacity: Number(token('--particle-line-opacity')) / 2, width: 1
                },
                move: { enable: true, speed: 0.75, out_mode: 'out' }
            },
            interactivity: {
                detect_on: 'window',
                events: {
                    onhover: { enable: matchMedia('(pointer: fine)').matches, mode: 'repulse' },
                    onclick: { enable: true, mode: 'push' },
                    resize: true
                },
                modes: { repulse: { distance: 72 }, push: { particles_nb: 1 } }
            },
            retina_detect: false
        });
        scene = window.pJSDom[0].pJS;
    }

    function update() {
        const active = Todo.canAnimate() && !document.hidden;
        layer.hidden = !Todo.canAnimate();
        if (scene) {
            cancelAnimationFrame(scene.fn.drawAnimFrame);
            if (active) scene.fn.vendors.draw();
        } else if (active && window.particlesJS) {
            start();
        } else if (active && !loading) {
            loading = true;
            const script = document.createElement('script');
            script.src = layer.dataset.source;
            script.onload = start;
            document.head.appendChild(script);
        }
    }

    document.addEventListener('todo:motionchange', update);
    document.addEventListener('visibilitychange', update);
    update();
})();
