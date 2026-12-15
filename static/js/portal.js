// Rich-text editor for textareas marked data-richtext (blog body)
document.querySelectorAll('textarea[data-richtext]').forEach(ta => {
  const bar = document.createElement('div'); bar.className = 'rte-bar';
  [['bold', '<b>B</b>'], ['italic', '<i>I</i>'], ['underline', '<u>U</u>'], ['insertUnorderedList', '• List'], ['insertOrderedList', '1. List'], ['removeFormat', 'Clear']]
    .forEach(([c, l]) => { const b = document.createElement('button'); b.type = 'button'; b.innerHTML = l; b.onclick = () => { document.execCommand(c); ed.focus(); }; bar.appendChild(b); });
  const h = document.createElement('select'); h.className = 'text-sm rounded border px-1'; h.innerHTML = '<option value="">Style</option><option value="H2">Heading</option><option value="H3">Subheading</option><option value="P">Paragraph</option>';
  h.onchange = () => { if (h.value) document.execCommand('formatBlock', false, h.value); h.value = ''; ed.focus(); }; bar.appendChild(h);
  const link = document.createElement('button'); link.type = 'button'; link.textContent = 'Link'; link.onclick = () => { const u = prompt('URL'); if (u) document.execCommand('createLink', false, u); }; bar.appendChild(link);
  const ed = document.createElement('div'); ed.className = 'rte'; ed.contentEditable = true; ed.innerHTML = ta.value;
  ta.style.display = 'none'; ta.before(bar, ed);
  const sync = () => ta.value = ed.innerHTML; ed.addEventListener('input', sync); ta.form && ta.form.addEventListener('submit', sync);
});
// Gallery upload preview
const gi = document.getElementById('galleryInput'), gp = document.getElementById('galleryPreview');
gi && gi.addEventListener('change', () => {
  gp.innerHTML = '';
  [...gi.files].forEach(f => { const img = document.createElement('img'); img.className = 'aspect-square w-full rounded-md object-cover'; img.src = URL.createObjectURL(f); gp.appendChild(img); });
});
