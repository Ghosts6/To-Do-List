(() => {
    const header = document.querySelector('.top-bar');
    const menu = document.getElementById('site-nav');
    const menuButton = document.querySelector('.menu-toggle');
    const scrollButton = document.getElementById('scrollToTopButton');
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const motionButton = document.querySelector('.motion-toggle');
    let paused = false;
    try {
        paused = localStorage.getItem('todo.pauseMotion') === 'true';
    } catch {
        // The control still works for this page without persistent storage.
    }

    function deviceAllowsMotion() {
        return !motion.matches && !navigator.connection?.saveData &&
            !(navigator.deviceMemory <= 2 || navigator.hardwareConcurrency <= 2);
    }

    function canAnimate() {
        return !paused && deviceAllowsMotion();
    }

    function setMotion() {
        document.documentElement.classList.toggle('motion-paused', !canAnimate());
        if (motionButton) {
            motionButton.hidden = !deviceAllowsMotion();
            motionButton.querySelector('span').textContent = paused ? 'Resume motion' : 'Pause motion';
            motionButton.querySelector('i').className = paused ? 'fas fa-play' : 'fas fa-pause';
        }
        document.dispatchEvent(new Event('todo:motionchange'));
    }

    motionButton?.addEventListener('click', () => {
        paused = !paused;
        try {
            localStorage.setItem('todo.pauseMotion', String(paused));
        } catch {
            // Browser storage is optional.
        }
        setMotion();
    });
    motion.addEventListener('change', setMotion);
    navigator.connection?.addEventListener?.('change', setMotion);
    setMotion();

    async function request(url, { method = 'GET', body, signal } = {}) {
        const headers = { Accept: 'application/json' };
        if (method !== 'GET') {
            headers['X-CSRFToken'] = document.querySelector('meta[name="csrf-token"]').content;
        }
        if (body && !(body instanceof FormData)) {
            headers['Content-Type'] = 'application/json';
            body = JSON.stringify(body);
        }

        let response;
        try {
            response = await fetch(url, { method, headers, body, signal });
        } catch (error) {
            if (error.name === 'AbortError') throw error;
            throw new Error('Could not reach the server. Check your connection and try again.', { cause: error });
        }
        if (response.redirected && new URL(response.url).pathname === '/login/') {
            window.location.assign('/login/?next=' + encodeURIComponent(location.pathname));
            throw new Error('Please log in again.');
        }
        const data = await response.json().catch(() => null);
        if (!response.ok || !data || data.error || data.success === false) {
            throw new Error(data?.error || data?.message || 'Something went wrong. Please try again.');
        }
        return data;
    }

    function notify(icon, title, text, options = {}) {
        return Swal.fire({
            icon, titleText: title, text,
            buttonsStyling: false,
            customClass: { confirmButton: 'btn', cancelButton: 'btn btn-outline' },
            ...options
        });
    }

    async function checkAuthenticated() {
        const { is_authenticated: signedIn } = await request('/check_authenticated/');
        if (header) {
            document.getElementById('login-button').hidden = signedIn;
            document.querySelector('.username-logout').hidden = !signedIn;
            document.querySelector('.mobile-welcome').hidden = !signedIn;
            if (signedIn) {
                const profile = await request('/get_user_profile/');
                document.getElementById('welcome-name').textContent = profile.username;
                document.querySelector('.mobile-welcome strong').textContent = profile.username;
            }
        }
        return signedIn;
    }

    // Django loads a new document per page. Reconstruct the outgoing tab at
    // the new viewport size, including when a page returns from the back cache.
    function navigationIndicator() {
        const current = menu.querySelector('[aria-current="page"]');
        if (!current) return () => {};
        const marker = document.createElement('span');
        marker.className = 'nav-indicator';
        current.append(marker);
        current.classList.add('has-indicator');
        const key = 'todo.lastTab';
        let previous;

        function slide() {
            if (!previous || !menu.offsetWidth) return;
            const from = previous.getBoundingClientRect();
            const to = current.getBoundingClientRect();
            previous = null;
            if (!canAnimate() || !marker.animate || !to.width) return;
            const offset = 'translate(' + (from.x - to.x) + 'px, ' + (from.y - to.y) + 'px)';
            marker.animate([
                { transform: offset + ' scaleX(' + from.width / to.width + ')' },
                { transform: 'translate(0, 0) scaleX(1)' }
            ], { duration: 400, easing: 'cubic-bezier(.22, .75, .2, 1)' });
        }

        function restore() {
            let path = document.referrer && new URL(document.referrer).pathname;
            try {
                path = sessionStorage.getItem(key) || path;
                sessionStorage.removeItem(key);
            } catch {
                // Same-origin navigation can also use the referrer.
            }
            if (path === '/') path = '/home/';
            previous = [...menu.querySelectorAll('a')].find(link => link !== current && link.pathname === path);
            slide();
        }

        window.addEventListener('pagehide', () => {
            try {
                sessionStorage.setItem(key, current.pathname);
            } catch {
                // Private browsing may disallow storage.
            }
        });
        window.addEventListener('pageshow', event => {
            if (event.persisted) restore();
        });
        restore();
        return slide;
    }

    const slideIndicator = header && navigationIndicator();
    function setMenu(open) {
        menu.classList.toggle('is-open', open);
        if (open) slideIndicator();
        menuButton.setAttribute('aria-expanded', String(open));
        menuButton.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
        menuButton.querySelector('i').className = open ? 'fas fa-xmark' : 'fas fa-bars';
    }

    if (header) {
        menuButton.addEventListener('click', () => {
            const open = !menu.classList.contains('is-open');
            setMenu(open);
            if (open) menu.querySelector('a').focus();
        });
        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && menu.classList.contains('is-open')) {
                setMenu(false);
                menuButton.focus();
            }
        });
        document.addEventListener('click', event => {
            if (!menuButton.contains(event.target)) setMenu(false);
        });
        document.addEventListener('focusin', event => {
            if (!header.contains(event.target)) setMenu(false);
        });
        matchMedia('(max-width: 800px)').addEventListener('change', () => setMenu(false));
        document.getElementById('logout-button').addEventListener('click', async event => {
            const button = event.currentTarget;
            button.disabled = true;
            try {
                await request('/logout/', { method: 'POST' });
                location.assign('/home/');
            } catch (error) {
                button.disabled = false;
                notify('error', 'Could not log out', error.message);
            }
        });
        // Keep the server-rendered navigation usable if the session check fails.
        checkAuthenticated().catch(() => {});
    }

    if (scrollButton) {
        const updateScrollButton = () => { scrollButton.hidden = window.scrollY <= 100; };
        updateScrollButton();
        window.addEventListener('scroll', updateScrollButton, { passive: true });
        scrollButton.addEventListener('click', () => {
            window.scrollTo({ top: 0 });
            document.querySelector('.logo-title')?.focus({ preventScroll: true });
        });
    }

    window.Todo = { request, notify, checkAuthenticated, canAnimate, motion };
})();
