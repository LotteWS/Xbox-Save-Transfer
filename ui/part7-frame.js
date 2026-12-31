for (const [k, cursor] of Object.entries({
    left: 'ew',
    right: 'ew',
    top: 'ns',
    bottom: 'ns',
    topleft: 'nwse',
    bottomright: 'nwse',
    topright: 'nesw',
    bottomleft: 'nesw'
  })) {
  const grip = document.createElement('div');
  grip.className = k;
  grip.style.cursor = cursor + '-resize';
  grip.onpointerdown = e => {
    if (!S.maximized && e.button === 0) {
      e.preventDefault();
      api().frame(k)
    }
  };
  el('edges').append(grip)
}
const nativeSync = window.syncFrame;
window.syncFrame = max => {
  el('edges').hidden = !!max;
  nativeSync(max)
};
