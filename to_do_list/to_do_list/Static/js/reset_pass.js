const resetForm = document.getElementById('reset-form');

Todo.submitAccountForm(resetForm, async data => {
    const password = data.get('new_password');
    if (password.length < 8 || password.length > 40) {
        return Todo.notify('error', 'Invalid password', 'Use between 8 and 40 characters.');
    }
    if (password !== data.get('confirm_password')) {
        return Todo.notify('error', 'Password mismatch', 'Both passwords must match.');
    }

    await Todo.request(resetForm.action, {
        method: 'POST',
        body: { new_password: password, confirm_password: data.get('confirm_password') }
    });
    await Todo.notify('success', 'Password reset', 'Your password has been reset.');
    location.assign(resetForm.querySelector('.back-to-login').href);
});
