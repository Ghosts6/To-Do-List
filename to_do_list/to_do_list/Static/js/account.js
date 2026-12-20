(() => {
    document.querySelectorAll('.toggle-password').forEach(button => {
        const input = document.getElementById(button.getAttribute('aria-controls'));
        const field = input.placeholder.toLowerCase();
        button.addEventListener('click', () => {
            const visible = input.type === 'password';
            input.type = visible ? 'text' : 'password';
            button.querySelector('i').className = visible ? 'fas fa-lock-open' : 'fas fa-lock';
            button.setAttribute('aria-label', (visible ? 'Hide ' : 'Show ') + field);
        });
    });

    Todo.submitAccountForm = (form, submit) => {
        form.addEventListener('submit', async event => {
            event.preventDefault();
            const button = form.querySelector('button[type="submit"]');
            if (button.disabled) return;
            button.disabled = true;
            try {
                await submit(new FormData(form));
            } catch (error) {
                await Todo.notify('error', 'Something went wrong', error.message);
            } finally {
                button.disabled = false;
            }
        });
    };
})();
