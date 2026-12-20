const preview = document.getElementById('diagram-preview');
document.querySelectorAll('.diagram').forEach(button => {
    button.addEventListener('click', () => {
        const image = button.querySelector('img').cloneNode();
        preview.querySelector('#diagram-title').textContent = image.alt;
        preview.querySelector('.diagram-scroll').replaceChildren(image);
        preview.showModal();
    });
});
preview.addEventListener('click', event => {
    if (event.target === preview) preview.close();
});
