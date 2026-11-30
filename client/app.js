const $ = s => document.querySelector(s), content = $('#content'), modal = $('#modal');
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
}[c]));
const today = () => new Date().toLocaleDateString('sv-SE');
const paths = {
    books: 'books',
    readers: 'readers',
    loans: 'book-loans'
};
const titles = {
    home: 'Главная',
    books: 'Каталог книг',
    readers: 'Читатели',
    loans: 'Выдачи книг',
    reports: 'Отчёты',
    import: 'Импорт книг'
};
const fields = {
    books: [
        ['title', 'Название', 1],
        ['author', 'Автор', 1],
        ['genre', 'Жанр', 1],
        ['publication_year', 'Год издания', 0, 'number'],
        ['publisher', 'Издательство'],
        ['isbn', 'ISBN'],
        ['total_copies', 'Всего экземпляров', 1, 'number'],
        [
            'available_copies',
            'Доступно экземпляров',
            1,
            'number'
        ]
    ],
    readers: [
        ['last_name', 'Фамилия', 1],
        ['first_name', 'Имя', 1],
        ['middle_name', 'Отчество'],
        ['phone', 'Телефон'],
        ['email', 'Электронная почта', 0, 'email'],
        ['card_number', 'Номер билета', 1],
        ['registration_date', 'Дата регистрации', 1, 'date']
    ],
    loans: [
        ['book_id', 'Книга', 1, 'select'],
        ['reader_id', 'Читатель', 1, 'select'],
        ['loan_date', 'Дата выдачи', 1, 'date'],
        ['due_date', 'Срок возврата', 1, 'date']
    ]
};
let tab = 'home', rows = [], books = [], readers = [];
const idKey = {
    books: 'book_id',
    readers: 'reader_id',
    loans: 'loan_id'
};
async function api(url, options = {}) {
    const r = await fetch(url, options);
    if (!r.ok) {
        let j = await r.json().catch(() => ({ detail: r.statusText }));
        throw Error(typeof j.detail === 'string' ? j.detail : j.detail.map(x => x.msg).join('; '));
    }
    return r.status === 204 ? null : r.json()
}
function notice(message, error = false) {
    const n = $('#notice');
    n.hidden = !message;
    n.textContent = message;
    n.className = error ? 'error' : '';
}
function full(r) {
    return r ? [r.last_name, r.first_name, r.middle_name].filter(Boolean).join(' ') : '—'
}
function endpoint(t, id = '') {
    return '/api/' + paths[t] + '/' + id;
}
function button(text, act, cls = '') {
    return `<button class="${cls}" data-action="${act}">${text}</button>`
}
function input(name, label, value = '', type = 'text', required = false) {
    return `<label>${esc(label)}<input name="${name}" type="${type}" value="${esc(value)}" ${required ? 'required' : ''} ${type === 'number' ? 'min="0" step="1"' : ''}></label>`
}
async function render(t = tab) {
    tab = t;
    notice('');
    $('#heading').textContent = titles[t];
    document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active', b.dataset.tab === t));
    try {
        if (t === 'home') {
            const [b, r, l] = await Promise.all([
                api(endpoint('books')),
                api(endpoint('readers')),
                api(endpoint('loans'))
            ]);
            content.innerHTML = '<div class="metrics">' + [
                ['Книг', b.length],
                ['Читателей', r.length],
                [
                    'Активные выдачи',
                    l.filter(x => x.status === 'Активна').length
                ],
                [
                    'Просрочено',
                    l.filter(x => x.status === 'Просрочена').length
                ]
            ].map(([k, v]) => `<div class="metric">${k}<strong>${v}</strong></div>`).join('') + '</div><div class="panel" style="margin-top:16px"><h2>Работа с каталогом</h2><p>Выберите раздел меню для поиска книг, регистрации читателей и оформления выдач.</p></div>';
            return;
        }
        if (t === 'reports') {
            readers = await api(endpoint('readers'));
            content.innerHTML = `<div class="report-grid"><div class="panel"><h3>Каталог книг</h3><p>Документ Word по шаблону.</p><a class="action" href="/api/reports/catalog">Скачать DOCX</a></div><form class="panel" id="loanReport"><h3>Ведомость выдач</h3>${input('start', 'Начало периода', today().slice(0, 4) + '-01-01', 'date', true)}${input('end', 'Конец периода', today(), 'date', true)}<button>Скачать XLSX</button></form><form class="panel" id="cardReport"><h3>Читательский билет</h3><label>Читатель<select name="reader_id" required><option value="">Выберите читателя</option>${readers.map(r => `<option value="${r.reader_id}">${esc(full(r))}</option>`).join('')}</select></label><button>Скачать PDF</button></form></div>`;
            $('#loanReport').onsubmit = e => {
                e.preventDefault();
                const p = new URLSearchParams(new FormData(e.target));
                if (p.get('start') > p.get('end')) return notice('Неверный период', true);
                location.href = '/api/reports/loans?' + p
            };
            $('#cardReport').onsubmit = e => {
                e.preventDefault();
                location.href = '/api/reports/card/' + new FormData(e.target).get('reader_id')
            };
            return;
        }
        if (t === 'import') {
            content.innerHTML = '<form class="panel" id="importForm"><h3>Загрузка списка книг</h3><p>Файл XLSX с заголовками title, author, genre, publication_year, publisher, isbn, total_copies, available_copies.</p><label>Выбрать файл<input name="file" type="file" accept=".xlsx" required></label><button>Импортировать</button></form>';
            $('#importForm').onsubmit = async e => {
                e.preventDefault();
                try {
                    const r = await api('/api/import/books', { method: 'POST', body: new FormData(e.target) });
                    notice('Добавлено: ' + r.added + '\n' + r.errors.join('\n'), r.errors.length > 0)
                } catch (e) {
                    notice(e.message, true)
                }
            };
            return;
        }
        if (t === 'loans') {
            [books, readers] = await Promise.all([api(endpoint('books')), api(endpoint('readers'))]);
        }
        let filters = t === 'books' ? input('title', 'Название') + input('author', 'Автор') + input('genre', 'Жанр') : t === 'readers' ? input('q', 'Фамилия или билет') : '<label>Статус<select name="status"><option value="">Все</option><option>Активна</option><option>Просрочена</option><option>Возвращена</option></select></label>';
        content.innerHTML = `<form class="toolbar" id="filter">${filters}<button type="submit" class="secondary">Найти</button><button type="button" id="add">${t === 'books' ? 'Добавить книгу' : t === 'readers' ? 'Добавить читателя' : 'Оформить выдачу'}</button></form><div class="records" id="records"></div>`;
        $('#filter').onsubmit = e => {
            e.preventDefault();
            loadRows()
        };
        $('#add').onclick = () => openForm();
        await loadRows();
    } catch (e) {
        notice(e.message, true)
    }
}
async function loadRows() {
    try {
        const p = new URLSearchParams(new FormData($('#filter')));
        for (const [k, v] of [...p]) if (!v) p.delete(k);
        rows = await api(endpoint(tab) + '?' + p);
        $('#records').innerHTML = rows.length ? rows.map(r => {
            let title = tab === 'books' ? r.title : tab === 'readers' ? full(r) : books.find(b => b.book_id === r.book_id)?.title || 'Книга ' + r.book_id;
            let sub = tab === 'books' ? `${esc(r.author)} · ${esc(r.genre)}` : tab === 'readers' ? `Билет № ${esc(r.card_number)}` : `${esc(full(readers.find(x => x.reader_id === r.reader_id)))} · ${esc(r.status)}`;
            let info = tab === 'books' ? `Доступно: ${r.available_copies} из ${r.total_copies}` : tab === 'readers' ? esc(r.phone || 'Телефон не указан') : `До ${esc(r.due_date)}`;
            return `<article class="record" data-id="${r[idKey[tab]]}"><h3>${esc(title)}</h3><p>${sub}</p><p>${info}</p><div class="actions">${button('Карточка', 'view')}${tab !== 'loans' ? button('Изменить', 'edit', 'secondary') : r.return_date ? '' : button('Возврат', 'return', 'secondary')}${button('Удалить', 'delete', 'danger')}</div></article>`
        }).join('') : '<div class="panel">Записи не найдены.</div>';
    } catch (e) {
        notice(e.message, true)
    }
}
function show(title, html) {
    $('#modalTitle').textContent = title;
    $('#modalBody').innerHTML = html;
    modal.showModal()
}
function openForm(r) {
    const t = tab, defaults = t === 'books' ? { total_copies: 1, available_copies: 1 } : t === 'readers' ? { registration_date: today() } : { loan_date: today(), due_date: today() };
    const data = r || defaults;
    let html = fields[t].map(([key, label, req, type]) => type === 'select' ? `<label>${label}<select name="${key}" required><option value="">Выберите</option>${(key === 'book_id' ? books.filter(b => b.available_copies > 0) : readers).map(x => `<option value="${x[key]}">${esc(key === 'book_id' ? x.title : full(x))}</option>`).join('')}</select></label>` : input(key, label, data[key] ?? '', type || 'text', req)).join('');
    show(r ? 'Редактирование' : t === 'books' ? 'Добавление книги' : t === 'readers' ? 'Регистрация читателя' : 'Оформление выдачи', `<form id="editForm">${html}<div class="actions"><button>Сохранить</button><button type="button" class="secondary" id="cancel">Отмена</button></div><div id="formError" role="alert"></div></form>`);
    $('#cancel').onclick = () => modal.close();
    $('#editForm').onsubmit = async e => {
        e.preventDefault();
        const obj = Object.fromEntries(new FormData(e.target));
        for (const [k, , req, type] of fields[t]) {
            if (!obj[k] && !req) obj[k] = null; else if (type === 'number' || type === 'select') obj[k] = Number(obj[k]);
        }
        try {
            await api(endpoint(t, r ? r[idKey[t]] : ''), {
                method: r ? 'PUT' : 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(obj)
            });
            modal.close();
            await loadRows();
            notice('Запись сохранена')
        } catch (e) {
            $('#formError').textContent = e.message;
            $('#formError').style.color = '#a33'
        }
    }
}
$('#close').onclick = () => modal.close();
content.addEventListener('click', async e => {
    const b = e.target.closest('[data-action]');
    if (!b) return;
    const id = Number(b.closest('[data-id]').dataset.id);
    try {
        const r = await api(endpoint(tab, id));
        switch (b.dataset.action) {
            case 'view':
                show('Карточка записи', '<dl>' + fields[tab].map(([k, l]) => `<dt>${l}</dt><dd>${esc(k === 'book_id' ? books.find(b => b.book_id === r[k])?.title : k === 'reader_id' ? full(readers.find(x => x.reader_id === r[k])) : r[k] ?? '—')}</dd>`).join('') + (tab === 'loans' ? `<dt>Статус</dt><dd>${esc(r.status)}</dd><dt>Возврат</dt><dd>${esc(r.return_date || '—')}</dd>` : '') + '</dl>');
                break;
            case 'edit':
                openForm(r);
                break;
            case 'delete':
                if (confirm('Удалить запись?')) {
                    await api(endpoint(tab, id), { method: 'DELETE' });
                    await loadRows();
                    notice('Запись удалена')
                }
                break;
            case 'return':
                if (confirm('Подтвердить возврат книги?')) {
                    await api(endpoint(tab, id) + '/return', { method: 'PUT' });
                    await loadRows();
                    notice('Возврат оформлен')
                }
                break;
        }
    } catch (e) {
        notice(e.message, true)
    }
});
document.querySelectorAll('nav button').forEach(b => b.onclick = () => render(b.dataset.tab));
render();
