document.querySelector('.start-btn').addEventListener('click', () => {
    const section = document.getElementById('task');
    section.scrollIntoView();
    section.querySelector('input[name="title"]').focus({ preventScroll: true });
});
