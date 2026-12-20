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
        document.documentElement.classList.toggle('motion-paused', paused);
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
            throw new Error('Could not reach the server. Check your connection and try again.');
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

    function setMenu(open) {
        menu.classList.toggle('is-open', open);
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
