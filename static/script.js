function confirmAction(message) {
  return window.confirm(message || 'Are you sure?');
}

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.flash').forEach((el) => {
    setTimeout(() => {
      el.style.transition = 'opacity .35s ease, transform .35s ease';
      el.style.opacity = '0';
      el.style.transform = 'translateY(-5px)';
      setTimeout(() => el.remove(), 400);
    }, 5000);
  });
});
