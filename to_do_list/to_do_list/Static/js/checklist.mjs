// A small orthographic model, lit and colored from the same tokens as the phones.
function buildBoard(three, color) {
    const board = new three.Group();
    const material = (token, roughness) => new three.MeshStandardMaterial({
        color: color(token), roughness
    });
    const green = material('--accent', .4);
    const edge = material('--social-hover-bg-color', .55);
    const ink = material('--main-bg-color', .72);
    const paper = material('--copy', .32);

    function rectangle(path, width, height, radius) {
        const x = width / 2;
        const y = height / 2;
        path.moveTo(-x + radius, -y);
        path.lineTo(x - radius, -y);
        path.quadraticCurveTo(x, -y, x, -y + radius);
        path.lineTo(x, y - radius);
        path.quadraticCurveTo(x, y, x - radius, y);
        path.lineTo(-x + radius, y);
        path.quadraticCurveTo(-x, y, -x, y - radius);
        path.lineTo(-x, -y + radius);
        path.quadraticCurveTo(-x, -y, -x + radius, -y);
        return path;
    }

    function raised(shape, depth, bevel) {
        return new three.ExtrudeGeometry(shape, {
            depth, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 4, curveSegments: 6
        });
    }

    function add(geometry, finish, x, y, z) {
        const mesh = new three.Mesh(geometry, finish);
        mesh.position.set(x, y, z);
        board.add(mesh);
    }

    const body = rectangle(new three.Shape(), 1.92, 2.32, .32);
    add(raised(body, .14, .09), edge, 0, -.08, -.2);
    add(raised(body, .1, .09), green, 0, -.08, -.025);

    const clip = rectangle(new three.Shape(), .86, .39, .095);
    clip.holes.push(rectangle(new three.Path(), .49, .19, .09));
    add(raised(clip, .13, .045), paper, 0, 1.04, .18);

    const tick = new three.Shape();
    tick.moveTo(-.19, .016);
    tick.lineTo(-.073, -.102);
    tick.lineTo(.155, .136);
    tick.lineTo(.205, .087);
    tick.lineTo(-.073, -.196);
    tick.lineTo(-.24, -.032);
    tick.closePath();
    const check = raised(tick, .026, .02);
    const line = raised(rectangle(new three.Shape(), .78, .07, .035), .03, .022);
    for (const y of [.47, -.06, -.59]) {
        add(check, ink, -.51, y, .18);
        add(line, ink, .31, y, .18);
    }
    board.rotation.set(-.19, -.46, .31, 'YXZ');
    return board;
}

export function createChecklist(three, host, canvas, context) {
    const renderer = new three.WebGLRenderer({ canvas, context, alpha: true, antialias: true });
    const camera = new three.OrthographicCamera(-2, 2, 1.8, -1.8, .1, 16);
    camera.position.z = 8;
    const scene = new three.Scene();
    const palette = getComputedStyle(host);
    const color = name => palette.getPropertyValue(name).trim();
    const board = buildBoard(three, color);
    const white = color('--copy');
    const key = new three.DirectionalLight(white, 2.3);
    key.position.set(-4, 6, 5);
    const rim = new three.DirectionalLight(white, 1.4);
    rim.position.set(4, 2, -2);
    scene.add(board, key, rim, new three.HemisphereLight(white, color('--social-hover-bg-color'), 1.85));
    host.append(canvas);

    let active = false;
    let frame;
    let time;
    let targetX = board.rotation.x;
    let targetY = board.rotation.y;

    function draw(now) {
        frame = null;
        if (!active || document.hidden || context.isContextLost()) return;
        const amount = 1 - Math.exp(-Math.min(50, now - (time || now - 16)) / 80);
        time = now;
        board.rotation.x += (targetX - board.rotation.x) * amount;
        board.rotation.y += (targetY - board.rotation.y) * amount;
        renderer.render(scene, camera);
        host.classList.add('is-rendered');
        // Stop scheduling frames once the model settles.
        if (Math.abs(targetX - board.rotation.x) + Math.abs(targetY - board.rotation.y) > .001) {
            requestDraw();
        }
    }

    function requestDraw() {
        if (active && !frame) frame = requestAnimationFrame(draw);
    }

    function resize() {
        if (!active || !host.clientHeight) return;
        const width = host.clientWidth;
        const height = host.clientHeight;
        renderer.setPixelRatio(Math.min(1.5, window.devicePixelRatio || 1));
        renderer.setSize(width, height, false);
        camera.right = camera.top * width / height;
        camera.left = -camera.right;
        camera.updateProjectionMatrix();
        requestDraw();
    }

    function tilt(event) {
        targetX = -.19 + (event.clientY / innerHeight - .5) * .44;
        targetY = -.46 + (event.clientX / innerWidth - .5) * .54;
        requestDraw();
    }

    function reset() {
        targetX = -.19;
        targetY = -.46;
        requestDraw();
    }

    const observer = new ResizeObserver(resize);
    function setActive(enable) {
        if (active === enable) return;
        active = enable;
        if (active) {
            observer.observe(host);
            window.addEventListener('pointermove', tilt, { passive: true });
            document.addEventListener('pointerleave', reset);
            resize();
        } else {
            cancelAnimationFrame(frame);
            frame = null;
            observer.disconnect();
            window.removeEventListener('pointermove', tilt);
            document.removeEventListener('pointerleave', reset);
            host.classList.remove('is-rendered');
        }
    }

    function dispose() {
        setActive(false);
        for (const geometry of new Set(board.children.map(mesh => mesh.geometry))) geometry.dispose();
        for (const finish of new Set(board.children.map(mesh => mesh.material))) finish.dispose();
        renderer.dispose();
        canvas.remove();
    }

    return { setActive, dispose };
}
