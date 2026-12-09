(() => {
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';
  async function post(url, body = {}) {
    const response = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf, 'X-Requested-With': 'XMLHttpRequest'}, body: JSON.stringify(body)});
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'Не вдалося виконати дію. Оновіть сторінку і спробуйте ще раз.');
    return data;
  }
  function insertComment(data) {
    if (document.getElementById(`comment-${data.id}`)) return;
    const list = document.querySelector('#comment-list');
    if (!list) return;
    let target = list;
    if (data.parent_id) {
      const parent = document.getElementById(`comment-${data.parent_id}`);
      if (parent) {
        target = parent.querySelector('.comment-thread');
        if (!target) { target = document.createElement('div'); target.className = 'comment-thread'; parent.append(target); }
      }
    }
    target.insertAdjacentHTML('beforeend', data.html);
  }
  document.addEventListener('submit', async event => {
    const form = event.target.closest('[data-async-comment]');
    if (!form) return;
    event.preventDefault();
    const field = form.querySelector('[name="content"]');
    const error = form.querySelector('[data-comment-error]');
    const button = form.querySelector('button[type="submit"],button:not([type])');
    if (button) button.disabled = true;
    if (error) error.textContent = '';
    try {
      const data = await post(form.dataset.endpoint, {content: field.value, parent_id: form.querySelector('[name="parent_id"]')?.value || null});
      insertComment(data);
      field.value = '';
      form.querySelector('[name="parent_id"]').value = '';
      document.getElementById(`comment-${data.id}`)?.scrollIntoView({behavior: 'smooth', block: 'center'});
    } catch (exception) { if (error) error.textContent = exception.message; }
    finally { if (button) button.disabled = false; }
  });
  document.addEventListener('click', async event => {
    const button = event.target.closest('[data-api]');
    if (button && !button.hasAttribute('data-report')) {
      event.preventDefault();
      button.disabled = true;
      try {
        const data = await post(button.dataset.api, button.dataset.payload ? JSON.parse(button.dataset.payload) : {});
        if ('liked' in data) { button.classList.toggle('active', data.liked); button.querySelector('[data-count]')?.replaceChildren(document.createTextNode(data.count)); }
        if ('saved' in data) { button.classList.toggle('active', data.saved); button.setAttribute('aria-pressed', String(data.saved)); }
        if ('following' in data) { button.textContent = data.following ? 'Відписатися' : 'Підписатися'; button.classList.toggle('active', data.following); }
        if ('solved' in data) location.reload();
        if (data.reported) button.textContent = 'Скаргу надіслано';
        if (data.deleted) button.closest('[data-comment]')?.remove();
      } catch (error) { window.alert(error.message); }
      finally { button.disabled = false; }
    }
    const reveal = event.target.closest('[data-spoiler-toggle]');
    if (reveal) { const content = reveal.nextElementSibling; content?.classList.toggle('revealed'); reveal.textContent = content?.classList.contains('revealed') ? 'Сховати спойлери' : 'Показати опис зі спойлерами'; }
    const spoiler = event.target.closest('[data-spoiler]:not([data-spoiler-toggle])');
    if (spoiler) spoiler.classList.toggle('revealed');
    const reply = event.target.closest('[data-reply]');
    if (reply) { const field = document.querySelector('[name="parent_id"]'); if (field) { field.value = reply.dataset.reply; document.querySelector('[name="content"]')?.focus(); } }
    const edit = event.target.closest('[data-edit-comment]');
    if (edit) { const content = window.prompt('Відредагуйте теорію:', edit.dataset.content); if (content !== null) { try { await post(edit.dataset.editComment, {content}); location.reload(); } catch (error) { window.alert(error.message); } } }
    const report = event.target.closest('[data-report]');
    if (report) { const reason = window.prompt('Чому цей вміст потребує уваги куратора?'); if (reason) { try { await post(report.dataset.api, {reason}); report.textContent = 'Скаргу надіслано'; report.disabled = true; } catch (error) { window.alert(error.message); } } }
  });
  document.querySelectorAll('.rich-editor').forEach(editor => {
    const textarea = document.getElementById(editor.dataset.target);
    editor.innerHTML = textarea.value;
    editor.addEventListener('input', () => { textarea.value = editor.innerHTML; });
    editor.closest('form')?.addEventListener('submit', () => { textarea.value = editor.innerHTML; });
    editor.parentElement.querySelectorAll('[data-command]').forEach(button => button.addEventListener('click', () => { editor.focus(); document.execCommand(button.dataset.command, false); textarea.value = editor.innerHTML; }));
  });
  document.querySelectorAll('[data-case-room]').forEach(node => {
    if (!window.io) return;
    const socket = io();
    const caseId = Number(node.dataset.caseRoom);
    socket.on('connect', () => socket.emit('join_case', {case_id: caseId}));
    socket.on('comment_added', insertComment);
    socket.on('comment_deleted', data => document.getElementById(`comment-${data.id}`)?.remove());
    socket.on('comment_changed', data => { const comment = document.getElementById(`comment-${data.id}`); if (comment) comment.querySelector('[data-comment-content]').innerHTML = data.html; });
    socket.on('case_status', data => { const status = document.querySelector('[data-case-status]'); if (status) { status.textContent = data.status === 'solved' ? 'Розкрита справа' : 'Відкрита справа'; status.classList.toggle('solved', data.status === 'solved'); } document.querySelectorAll('.comment-card').forEach(card => { card.classList.remove('solution'); card.querySelector('.solution-ribbon')?.remove(); }); if (data.solution_id) { const card = document.getElementById(`comment-${data.solution_id}`); if (card) { card.classList.add('solution'); card.insertAdjacentHTML('afterbegin', '<p class="solution-ribbon mt-2">✦ Правильна розгадка</p>'); } } });
  });
  if (window.io && document.body.dataset.authenticated === 'true') {
    const socket = io();
    const syncCount = async () => { try { const response = await fetch('/api/notifications/unread-count'); const data = await response.json(); const badge = document.querySelector('.notification-count'); if (badge) badge.textContent = String(data.count); else if (data.count) document.querySelector('.notification-link')?.insertAdjacentHTML('beforeend', `<span class="notification-count">${data.count}</span>`); } catch (_) {} };
    socket.on('connect', syncCount);
    socket.on('notification', data => { const count = document.querySelector('.notification-count'); if (count) count.textContent = String(Number(count.textContent || '0') + 1); else { const link = document.querySelector('.notification-link'); if (link) link.insertAdjacentHTML('beforeend', '<span class="notification-count">1</span>'); } });
  }
})();
