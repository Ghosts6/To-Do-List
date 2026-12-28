(() => {
    const container = document.getElementById('faqContainer');
    const search = document.getElementById('faq-search');
    const status = document.getElementById('faq-status');
    const back = document.getElementById('back-to-search');
    const empty = document.querySelector('.faq-empty');

    function showEmpty(message, label, action) {
        empty.querySelector('p').textContent = message;
        const button = empty.querySelector('button');
        button.textContent = label;
        button.onclick = action;
        empty.hidden = false;
        back.hidden = true;
    }

    function filterQuestions() {
        const query = search.value.trim().toLowerCase();
        let count = 0;
        for (const item of container.children) {
            item.hidden = !item.textContent.toLowerCase().includes(query);
            if (!item.hidden) count++;
        }
        empty.hidden = true;
        const total = container.childElementCount;
        const label = total === 1 ? ' question' : ' questions';
        status.textContent = (query ? count + ' of ' : '') + total + label;
        back.hidden = count < 8;
        if (!count) {
            showEmpty('No matching questions. Try another search.', 'Clear search', () => {
                search.value = '';
                filterQuestions();
                search.focus();
            });
        }
    }

    async function fetchFaqs() {
        container.setAttribute('aria-busy', 'true');
        empty.hidden = true;
        search.disabled = true;
        try {
            const { faqs } = await Todo.request('/faqs_api/');
            container.replaceChildren();
            faqs.forEach((faq, index) => {
                const item = document.getElementById('faq-item').content.cloneNode(true);
                const button = item.querySelector('.question');
                const answer = item.querySelector('.answer');
                button.querySelector('span').textContent = faq.question;
                answer.id = 'answer-' + index;
                answer.querySelector('p').textContent = faq.answer;
                button.setAttribute('aria-controls', answer.id);
                button.addEventListener('click', () => {
                    answer.hidden = !answer.hidden;
                    button.setAttribute('aria-expanded', String(!answer.hidden));
                    button.querySelector('i').className = answer.hidden
                        ? 'fas fa-plus-circle toggle-answer' : 'fas fa-minus-circle toggle-answer';
                });
                container.append(item);
            });
            search.disabled = false;
            filterQuestions();
        } catch (error) {
            container.replaceChildren();
            showEmpty(error.message, 'Try again', fetchFaqs);
            status.textContent = 'Could not load questions.';
        } finally {
            container.setAttribute('aria-busy', 'false');
        }
    }

    search.addEventListener('input', filterQuestions);
    fetchFaqs();
})();
