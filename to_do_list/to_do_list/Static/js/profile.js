(() => {
    const manager = document.getElementById('categories');
    document.getElementById('manage-categories').addEventListener('click', () => manager.showModal());
    document.getElementById('close-categories').addEventListener('click', () => manager.close());
    if (location.hash === '#categories' || manager.querySelector('[role="alert"]')) {
        manager.showModal();
        history.replaceState(null, '', location.pathname + location.search);
    }
    const tabs = [...document.querySelectorAll('.tab-btn')];
    const tabList = document.querySelector('.task-nav');
    const panels = document.querySelector('.panels');
    const summary = document.querySelector('.summary');
    const createForm = document.getElementById('create-task-form');
    const categories = new Map(tabs.slice(0, -1).map(tab => [
        tab.dataset.category, document.getElementById(tab.dataset.category).querySelector('.task-list')
    ]));
    const tasks = new Map();
    const statuses = document.getElementById('task-editor').content.querySelector('[name=status]').options;
    const narrow = matchMedia('(max-width: 880px)');
    const clone = id => document.getElementById(id).content.firstElementChild.cloneNode(true);

    function selectTab(category) {
        for (const tab of tabs) {
            const selected = tab.dataset.category === category;
            const panel = document.getElementById(tab.dataset.category);
            tab.classList.toggle('active', selected);
            tab.setAttribute('aria-selected', String(selected));
            tab.tabIndex = selected ? 0 : -1;
            panel.hidden = !selected;
            panel.classList.toggle('active', selected);
        }
    }

    function updateOrientation() {
        tabList.setAttribute('aria-orientation', narrow.matches ? 'horizontal' : 'vertical');
    }
    narrow.addEventListener('change', updateOrientation);
    updateOrientation();

    tabList.addEventListener('click', event => {
        const tab = event.target.closest('.tab-btn');
        if (!tab) return;
        selectTab(tab.dataset.category);
        if (narrow.matches) document.getElementById(tab.dataset.category).scrollIntoView({ block: 'nearest' });
    });
    tabList.addEventListener('keydown', event => {
        const index = tabs.indexOf(event.target);
        if (index === -1) return;
        const next = {
            ArrowRight: (index + 1) % tabs.length,
            ArrowDown: (index + 1) % tabs.length,
            ArrowLeft: (index + tabs.length - 1) % tabs.length,
            ArrowUp: (index + tabs.length - 1) % tabs.length,
            Home: 0,
            End: tabs.length - 1
        }[event.key];
        if (next === undefined) return;
        event.preventDefault();
        selectTab(tabs[next].dataset.category);
        tabs[next].focus();
    });

    function updateCounts() {
        summary.setAttribute('aria-busy', 'false');
        const active = [...tasks.values()];
        document.getElementById('count-active').textContent = active.length;
        document.getElementById('count-pending').textContent = active.filter(t => t.status === 'pending').length;
        document.getElementById('count-progress').textContent = active.filter(t => t.status === 'in_progress').length;
        for (const [key, list] of categories) {
            const counter = document.querySelector('#tab-' + key + ' .tab-count');
            counter.textContent = list.querySelectorAll('.task-item').length;
            if (!list.childElementCount) list.append(clone('task-empty'));
        }
    }

    function fillRow(row, task) {
        const description = task.description || '';
        row.dataset.taskId = task.id;
        row.querySelector('.task-title').textContent = task.title;
        row.querySelector('.task-desc-short').textContent =
            description.length > 50 ? description.slice(0, 50) + '…' : description;
        const detail = row.querySelector('.task-desc-full');
        detail.id = 'task-detail-' + task.id;
        detail.querySelector('p').textContent = description || 'No description.';
        row.querySelector('.toggle-desc').setAttribute('aria-controls', detail.id);
        const status = row.querySelector('.task-status');
        status.dataset.state = task.status;
        status.querySelector('span').textContent = [...statuses].find(o => o.value === task.status)?.text || task.status;
    }

    // A task can be created while the initial list is still in flight.
    let latestRead = 0;
    async function loadTasks() {
        const read = ++latestRead;
        summary.setAttribute('aria-busy', 'true');
        for (const list of categories.values()) list.setAttribute('aria-busy', 'true');
        try {
            const data = await Todo.request('/tasks/');
            if (read !== latestRead) return;
            tasks.clear();
            for (const list of categories.values()) list.replaceChildren();
            for (const task of data.tasks) {
                if (!categories.has(task.category)) continue;
                tasks.set(task.id, task);
                const row = clone('task-row');
                fillRow(row, task);
                categories.get(task.category).append(row);
            }
            updateCounts();
        } catch (error) {
            if (read !== latestRead) return;
            summary.setAttribute('aria-busy', 'false');
            for (const total of summary.querySelectorAll('dd')) total.textContent = '?';
            for (const list of categories.values()) {
                const message = clone('task-empty');
                message.querySelector('p').textContent = error.message;
                const retry = message.querySelector('button');
                retry.classList.replace('add-here', 'retry');
                retry.textContent = 'Try again';
                list.replaceChildren(message);
            }
        } finally {
            if (read === latestRead) {
                for (const list of categories.values()) list.setAttribute('aria-busy', 'false');
            }
        }
    }

    function toggleDescription(row, button) {
        const detail = row.querySelector('.task-desc-full');
        detail.hidden = !detail.hidden;
        row.querySelector('.task-desc-short').hidden = !detail.hidden;
        button.setAttribute('aria-expanded', String(!detail.hidden));
        button.title = detail.hidden ? 'Expand' : 'Collapse';
        button.setAttribute('aria-label', button.title + ' description');
    }

    function enableEditMode(row, task) {
        const editor = clone('task-editor');
        editor.elements.title.value = task.title;
        editor.elements.description.value = task.description || '';
        editor.elements.category.value = task.category;
        editor.elements.status.value = task.status;
        row.querySelector('.task-view').hidden = true;
        row.append(editor);
        editor.elements.title.focus();
    }

    function closeEditor(row) {
        row.querySelector('.task-editor').remove();
        row.querySelector('.task-view').hidden = false;
        row.querySelector('.edit-task').focus();
    }

    function removeTask(row, task) {
        tasks.delete(task.id);
        row.remove();
        updateCounts();
        document.getElementById('tab-' + task.category).focus({ preventScroll: true });
    }

    async function deleteTask(row, task) {
        const choice = await Todo.notify('warning', 'Delete this task?', task.title, {
            showCancelButton: true, confirmButtonText: 'Delete task', focusCancel: true
        });
        if (!choice.isConfirmed) return;
        const controls = row.querySelectorAll('button');
        controls.forEach(button => { button.disabled = true; });
        try {
            await Todo.request(`/tasks/${task.id}/delete/`, { method: 'DELETE' });
            removeTask(row, task);
            Todo.notify('success', 'Deleted!', 'Task deleted successfully.', { timer: 1500, showConfirmButton: false });
        } catch (error) {
            controls.forEach(button => { button.disabled = false; });
            Todo.notify('error', 'Could not delete the task', error.message);
        }
    }

    panels.addEventListener('click', event => {
        const button = event.target.closest('button');
        if (!button) return;
        if (button.classList.contains('retry')) {
            button.disabled = true;
            loadTasks();
            return;
        }
        if (button.classList.contains('add-here')) {
            createForm.elements.category.value = button.closest('.panel').id;
            selectTab('create_task');
            createForm.elements.title.focus();
            return;
        }
        const row = button.closest('.task-item');
        if (!row) return;
        const task = tasks.get(Number(row.dataset.taskId));
        if (button.classList.contains('toggle-desc')) toggleDescription(row, button);
        if (button.classList.contains('edit-task')) enableEditMode(row, task);
        if (button.classList.contains('discard-task')) closeEditor(row);
        if (button.classList.contains('delete-task')) deleteTask(row, task);
    });

    panels.addEventListener('submit', async event => {
        const editor = event.target;
        if (!editor.matches('.task-editor')) return;
        event.preventDefault();
        const row = editor.closest('.task-item');
        const task = tasks.get(Number(row.dataset.taskId));
        const changes = {
            title: editor.elements.title.value.trim(),
            description: editor.elements.description.value.trim(),
            category: editor.elements.category.value,
            status: editor.elements.status.value
        };
        if (!changes.title) {
            Todo.notify('error', 'Check the task details', 'Title cannot be empty.');
            return;
        }
        for (const field of editor.elements) field.disabled = true;
        try {
            await Todo.request(`/tasks/${task.id}/update/`, { method: 'PUT', body: changes });
            if (changes.status === 'completed') {
                removeTask(row, task);
            } else {
                const moved = task.category !== changes.category;
                Object.assign(task, changes);
                if (moved) {
                    categories.get(task.category).prepend(row);
                    selectTab(task.category);
                }
                fillRow(row, task);
                closeEditor(row);
                updateCounts();
            }
            Todo.notify('success', 'Task Updated', 'Your task was updated successfully!');
        } catch (error) {
            for (const field of editor.elements) field.disabled = false;
            Todo.notify('error', 'Could not update the task', error.message);
        }
    });

    createForm.addEventListener('task:created', async event => {
        const task = event.detail;
        const list = categories.get(task.category);
        selectTab(task.category);
        if (list.querySelector('.retry') || list.getAttribute('aria-busy') === 'true') {
            await loadTasks();
            return;
        }
        const row = clone('task-row');
        tasks.set(task.id, task);
        fillRow(row, task);
        list.querySelector('.task-empty')?.remove();
        list.prepend(row);
        list.scrollTop = 0;
        updateCounts();
    });

    loadTasks();
})();
