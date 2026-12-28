(() => {
    const form = document.getElementById('create-task-form');
    const submit = form.querySelector('.submit');
    const draftKey = 'todo.new-task';

    function loginWithDraft(data) {
        try {
            sessionStorage.setItem(draftKey, JSON.stringify(data));
        } catch {
            // Account access still works when browser storage is disabled.
        }
        location.assign('/login/?next=' + encodeURIComponent('/home/#task'));
    }

    if (location.hash === '#task') {
        try {
            const draft = JSON.parse(sessionStorage.getItem(draftKey));
            if (draft) {
                for (const key of ['title', 'category', 'description']) {
                    form.elements.namedItem(key).value = draft[key] || '';
                }
                sessionStorage.removeItem(draftKey);
            }
        } catch {
            // A missing or unavailable draft leaves the form ready for input.
        }
    }

    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (submit.disabled) return;

        const fields = new FormData(form);
        const task = {
            title: fields.get('title').trim(),
            category: fields.get('category'),
            description: fields.get('description').trim()
        };
        if (!task.title || !task.category || !task.description) {
            await Todo.notify('error', 'Check the task details', 'All fields are required.');
            return;
        }

        submit.disabled = true;
        try {
            if (form.closest('#task') && !(await Todo.checkAuthenticated())) {
                loginWithDraft(task);
                return;
            }
            const created = await Todo.request(form.action, { method: 'POST', body: task });
            form.reset();
            form.dispatchEvent(new CustomEvent('task:created', {
                detail: { ...task, status: 'pending', ...created }
            }));
            await Todo.notify('success', 'Task Created', 'Your task was created successfully!');
        } catch (error) {
            Todo.notify('error', 'Could not create the task', error.message);
        } finally {
            submit.disabled = false;
        }
    });
})();
