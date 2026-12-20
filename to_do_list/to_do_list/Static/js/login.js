(() => {
    const container = document.getElementById('container');
    const login = document.getElementById('loginForm');
    const signup = document.getElementById('signUpForm');

    function showSignup(active) {
        container.classList.toggle('right-panel-active', active);
        container.querySelector('.sign-in-container').hidden = active;
        container.querySelector('.sign-up-container').hidden = !active;
        container.querySelector('.overlay-left').hidden = !active;
        container.querySelector('.overlay-right').hidden = active;
        container.querySelectorAll('input[type="text"][autocomplete$="password"]').forEach(input => {
            input.parentElement.querySelector('.toggle-password').click();
        });
        (active ? signup : login).elements.username.focus();
    }
    document.getElementById('signUp').addEventListener('click', () => showSignup(true));
    document.getElementById('signIn').addEventListener('click', () => showSignup(false));

    async function authenticate(form, data, message) {
        const result = await Todo.request(form.action, { method: 'POST', body: data });
        await Todo.notify('success', 'Operation successful', message, {
            showConfirmButton: false, timer: 800
        });
        location.assign(result.is_superuser ? '/admin/' : container.dataset.nextUrl);
    }

    Todo.submitAccountForm(login, data => authenticate(login, data, 'Login successful!'));
    Todo.submitAccountForm(signup, data => {
        const password = data.get('password');
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.get('email'))) {
            return Todo.notify('error', 'Invalid email', 'Please enter a valid email address.');
        }
        if (password !== data.get('password_confirm')) {
            return Todo.notify('error', 'Password mismatch', 'Passwords do not match.');
        }
        if (password.length < 8 || !/[a-zA-Z]/.test(password)) {
            return Todo.notify('error', 'Invalid password', 'Use at least 8 characters, including a letter.');
        }
        return authenticate(signup, data, 'Signup successful!');
    });
})();
