let activeReadingToggle = null;

function setReadingOptions(toggle, expanded) {
  const options = toggle.parentElement.querySelector('.kanji-reading-options');
  options.hidden = !expanded;
  toggle.setAttribute('aria-expanded', String(expanded));
  activeReadingToggle = expanded ? toggle : null;
}

const readingRowTemplate = document.getElementById('batch-row-template');
const readingContainers = readingRowTemplate ? [document, readingRowTemplate.content] : [document];
for (const container of readingContainers) {
  for (const toggle of container.querySelectorAll('[data-reading-toggle]')) {
    toggle.hidden = false;
  }
}

document.addEventListener('click', (event) => {
  const toggle = event.target.closest('[data-reading-toggle]');
  const wasOpen = activeReadingToggle === toggle;
  if (activeReadingToggle) setReadingOptions(activeReadingToggle, false);
  if (toggle && !wasOpen) setReadingOptions(toggle, true);

  const choice = event.target.closest('[data-reading-choice]');
  if (!choice) return;
  const field = choice.closest('.kanji-reading-field').querySelector('input, textarea');
  field.value = choice.dataset.readingChoice;
  field.focus();
});

document.addEventListener('focusin', (event) => {
  if (activeReadingToggle && !activeReadingToggle.parentElement.contains(event.target)) {
    setReadingOptions(activeReadingToggle, false);
  }
});

document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape' || !activeReadingToggle) return;
  event.preventDefault();
  const toggle = activeReadingToggle;
  setReadingOptions(toggle, false);
  toggle.focus();
});
