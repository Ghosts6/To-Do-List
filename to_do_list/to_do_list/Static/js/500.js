(() => {
    setTimeout(() => document.body.classList.remove('loading'), Todo.canAnimate() ? 1000 : 0);

    const retry = document.getElementById('retry-page');
    if (retry) {
        retry.hidden = false;
        retry.addEventListener('click', () => location.reload());
    }

    const notice = document.getElementById('redirect-notice');
    const time = notice.querySelector('time');
    const home = document.getElementById('home-link');
    const deadline = Date.now() + 120000;
    const countdown = setInterval(() => {
        const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
        time.textContent = Math.floor(remaining / 60) + ':' + String(remaining % 60).padStart(2, '0');
        time.dateTime = 'PT' + remaining + 'S';
        if (!remaining) {
            clearInterval(countdown);
            location.assign(home.href);
        }
    }, 1000);
    notice.hidden = false;
    document.getElementById('cancel-redirect').addEventListener('click', () => {
        clearInterval(countdown);
        notice.hidden = true;
        home.focus();
    });
})();
