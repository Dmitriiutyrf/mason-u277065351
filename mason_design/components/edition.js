document.querySelectorAll('[data-slides]').forEach(frame => {
  const slides = JSON.parse(frame.dataset.slides);
  const photo = frame.querySelector('img');
  let index = 0;
  frame.querySelectorAll('[data-step]').forEach(button => {
    button.addEventListener('click', () => {
      index = (index + Number(button.dataset.step) + slides.length) % slides.length;
      const [src, label] = slides[index];
      photo.src = src;
      photo.alt = label;
      frame.querySelector('output').textContent = `0${index + 1} / 0${slides.length}`;
      frame.querySelector('[data-caption]').textContent = label;
      photo.classList.remove('changing');
      requestAnimationFrame(() => requestAnimationFrame(() => photo.classList.add('changing')));
    });
  });
});
document.querySelectorAll('.tape').forEach(tape => {
  const duplicate = tape.querySelector('span').cloneNode(true);
  duplicate.setAttribute('aria-hidden', 'true');
  tape.append(duplicate);
  const control = tape.querySelector('button');
  control.onclick = () => {
    const paused = tape.toggleAttribute('data-paused');
    control.setAttribute('aria-pressed', paused);
    control.textContent = paused ? '▷' : 'Ⅱ';
  };
});
