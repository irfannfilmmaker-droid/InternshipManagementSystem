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


// Profile editor interactions.
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.profile-section-nav a').forEach((link) => {
    link.addEventListener('click', () => {
      document.querySelectorAll('.profile-section-nav a').forEach((item) => item.classList.remove('is-active'));
      link.classList.add('is-active');
    });
  });

  const sectionLinks = Array.from(document.querySelectorAll('.profile-section-nav a'));
  const observedSections = sectionLinks
    .map((link) => document.querySelector(link.getAttribute('href')))
    .filter(Boolean);
  if ('IntersectionObserver' in window && observedSections.length) {
    const observer = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (!visible) return;
      sectionLinks.forEach((link) => link.classList.toggle('is-active', link.getAttribute('href') === `#${visible.target.id}`));
    }, { rootMargin: '-110px 0px -65% 0px', threshold: [0, 0.1, 0.25, 0.5] });
    observedSections.forEach((section) => observer.observe(section));
  }

  document.querySelectorAll('[id$="-photo-input"]').forEach((input) => {
    input.addEventListener('change', () => {
      const file = input.files && input.files[0];
      if (!file) return;
      if (!file.type.startsWith('image/')) return;
      const prefix = input.id.startsWith('student') ? 'student' : 'company';
      const preview = document.getElementById(`${prefix}-photo-preview`);
      const placeholder = document.getElementById(`${prefix}-photo-placeholder`);
      if (preview) {
        if (preview.dataset.objectUrl) URL.revokeObjectURL(preview.dataset.objectUrl);
        preview.dataset.objectUrl = URL.createObjectURL(file);
        preview.src = preview.dataset.objectUrl;
        preview.hidden = false;
      }
      if (placeholder) placeholder.hidden = true;
    });
  });

  const experienceList = document.getElementById('experience-list');
  const addExperience = document.getElementById('add-experience');
  const experienceTemplate = document.getElementById('experience-template');
  const renumberExperiences = () => {
    if (!experienceList) return;
    experienceList.querySelectorAll('.experience-row').forEach((row, index) => {
      const heading = row.querySelector('.experience-row-top strong');
      if (heading) heading.textContent = `Experience or project ${index + 1}`;
      const remove = row.querySelector('.remove-experience');
      if (remove) remove.hidden = experienceList.querySelectorAll('.experience-row').length === 1;
    });
  };
  if (addExperience && experienceList && experienceTemplate) {
    addExperience.addEventListener('click', () => {
      experienceList.appendChild(experienceTemplate.content.cloneNode(true));
      renumberExperiences();
      const rows = experienceList.querySelectorAll('textarea');
      if (rows.length) rows[rows.length - 1].focus();
    });
    experienceList.addEventListener('click', (event) => {
      const button = event.target.closest('.remove-experience');
      if (!button) return;
      const row = button.closest('.experience-row');
      if (experienceList.querySelectorAll('.experience-row').length === 1) {
        const textarea = row.querySelector('textarea');
        if (textarea) textarea.value = '';
      } else if (row) {
        row.remove();
      }
      renumberExperiences();
    });
    renumberExperiences();
  }

  const studentForm = document.getElementById('student-profile-form');
  if (studentForm) {
    studentForm.addEventListener('submit', () => {
      const first = (document.getElementById('first-name-input')?.value || '').trim();
      const last = (document.getElementById('last-name-input')?.value || '').trim();
      const nameInput = document.getElementById('full-name-input');
      if (nameInput) nameInput.value = [first, last].filter(Boolean).join(' ');
    });
  }
});
