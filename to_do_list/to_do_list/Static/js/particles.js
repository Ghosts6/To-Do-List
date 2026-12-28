(() => {
    const layer = document.getElementById('particles-js');
    const colors = getComputedStyle(document.documentElement);
    const token = name => colors.getPropertyValue(name).trim();
    let scene;
    let loading = false;

    function particleCount() {
        const compact = innerWidth <= 760;
        const target = Math.round(innerWidth * innerHeight / (compact ? 6400 : 8500));
        return Math.max(40, Math.min(compact ? 80 : 180, target));
    }

    function resize() {
        const delta = particleCount() - scene.particles.array.length;
        if (delta > 0) scene.fn.modes.pushParticles(delta);
        if (delta < 0) scene.fn.modes.removeParticles(-delta);
    }

    function start() {
        if (!window.particlesJS || scene || !Todo.canAnimate() || document.hidden) return;
        const compact = matchMedia('(max-width: 760px)').matches;
        particlesJS('particles-js', {
            particles: {
                number: { value: particleCount(), density: { enable: false } },
                color: { value: token('--particle-dot') },
                shape: {
                    type: ['circle', 'circle', 'triangle', 'edge', 'polygon', 'star'],
                    polygon: { nb_sides: 5 },
                    stroke: { width: 0, color: token('--particle-stroke') }
                },
                opacity: { value: Number(token('--particle-opacity')), random: true },
                size: { value: compact ? 2.6 : 3.3, random: true },
                line_linked: {
                    enable: true, distance: compact ? 104 : 142, color: token('--particle-line'),
                    opacity: Number(token('--particle-line-opacity')) * .55, width: 1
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
        window.addEventListener('resize', resize);
        // Keep the original click effect while bounding the pairwise line calculations.
        window.addEventListener('click', () => {
            if (scene.particles.array.length > particleCount() + 10) scene.fn.modes.removeParticles(1);
        });
    }

    function update() {
        const active = Todo.canAnimate() && !document.hidden;
        layer.hidden = !Todo.canAnimate();
        if (scene) {
            cancelAnimationFrame(scene.fn.drawAnimFrame);
            scene.interactivity.events.onclick.enable = active;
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
