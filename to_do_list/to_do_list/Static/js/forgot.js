const forgotForm = document.getElementById('forgot-form');

Todo.submitAccountForm(forgotForm, async data => {
    const email = data.get('email').trim();
    if (!email) {
        await Todo.notify('warning', 'Email required', 'Please enter your email address.');
        forgotForm.elements.email.focus();
        return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        await Todo.notify('error', 'Invalid email', 'Please enter a valid email address.');
        forgotForm.elements.email.focus();
        return;
    }
    const result = await Todo.request(forgotForm.action, { method: 'POST', body: { email } });
    forgotForm.reset();
    await Todo.notify('success', 'Email sent', result.message);
});
