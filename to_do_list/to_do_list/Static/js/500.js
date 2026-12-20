setTimeout(() => document.body.classList.remove('loading'), Todo.motion.matches ? 0 : 1000);

const redirectNotice = document.getElementById('redirect-notice');
const returnHome = setTimeout(() => {
    location.assign(document.getElementById('home-link').href);
}, 120000);
redirectNotice.hidden = false;
document.getElementById('cancel-redirect').addEventListener('click', () => {
    clearTimeout(returnHome);
    redirectNotice.hidden = true;
    document.getElementById('home-link').focus();
});
