// Без JavaScript ссылка ведёт прямо к оригиналу фотографии.
(() => {
  const links = Array.from(document.querySelectorAll('[data-zoom]'));
  const viewer = document.createElement('dialog');
  if (!links.length || !viewer.showModal) return;
  viewer.className = 'viewer';
  viewer.setAttribute('aria-labelledby', 'photo-caption');
  viewer.innerHTML = `
    <button class="close-photo" type="button" aria-label="Закрыть" autofocus>×</button>
    <img alt="">
    <div class="controls">
      <button type="button" aria-label="Предыдущее фото">←</button>
      <span class="caption" id="photo-caption" aria-live="polite"></span>
      <button type="button" aria-label="Следующее фото">→</button>
    </div>`;
  document.body.append(viewer);
  const [close, previous, next] = viewer.querySelectorAll('button');
  const img = viewer.querySelector('img');
  const caption = viewer.querySelector('.caption');
  let current = 0;
  function show(index) {
    current = (index + links.length) % links.length;
    const link = links[current];
    img.src = link.href;
    img.alt = link.querySelector('img').alt;
    caption.textContent = link.parentElement.querySelector('h3').textContent;
  }
  links.forEach((link, index) => link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    show(index);
    viewer.showModal();
  }));
  previous.onclick = () => show(current - 1);
  next.onclick = () => show(current + 1);
  close.onclick = () => viewer.close();
  viewer.addEventListener('click', event => {
    if (event.target === viewer) viewer.close();
  });
  viewer.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft') previous.click();
    if (event.key === 'ArrowRight') next.click();
  });
})();
