/* Project specific Javascript goes here. */

// Lets pages suggest the calendar app a phone most likely uses. iPads report a Mac user agent, hence the touch check.
const userAgent = navigator.userAgent;
if (/iPhone|iPad|iPod/.test(userAgent) || (/Macintosh/.test(userAgent) && navigator.maxTouchPoints > 1)) {
  document.documentElement.dataset.device = 'ios';
} else if (/Android/.test(userAgent)) {
  document.documentElement.dataset.device = 'android';
}

// On phones and tablets, a copy button with data-share-label opens the device's share sheet instead.
const canShare = 'share' in navigator && window.matchMedia('(pointer: coarse)').matches;
if (canShare) {
  document.querySelectorAll('[data-share-label]').forEach(function (button) {
    button.querySelector('.copy-label').textContent = button.dataset.shareLabel;
    button.querySelector('.bi').className = 'bi bi-share me-1';
  });
}

// Any button with data-copy="text" copies that text and says "Copied" for a moment.
document.addEventListener('click', function (e) {
  const button = e.target.closest('[data-copy]');
  if (!button || button.dataset.copying) return;
  if (canShare && button.dataset.shareLabel) {
    navigator.share({ title: button.dataset.shareTitle, url: button.dataset.copy }).catch(function () {});
    return;
  }
  button.dataset.copying = 'true';
  const label = button.querySelector('.copy-label') || button;
  const original = label.textContent;
  let finished = false;
  navigator.clipboard.writeText(button.dataset.copy).then(
    function () {
      if (!finished) label.textContent = document.body.dataset.copiedLabel;
    },
    function () {
      if (!finished) label.textContent = document.body.dataset.copyFailedLabel;
    },
  );
  // The clipboard can stall, so the button resets on a timer, not on the promise.
  setTimeout(function () {
    finished = true;
    label.textContent = original;
    delete button.dataset.copying;
  }, 2000);
});

// The server renders "today" in UTC, so a page about today reloads its content if the visitor is on another day.
document.addEventListener('DOMContentLoaded', function () {
  const page = document.querySelector('[data-rendered-date]');
  const localDate = new Date().toLocaleDateString('sv-SE'); // Swedish dates are YYYY-MM-DD
  if (page && page.dataset.renderedDate !== localDate) {
    htmx.ajax('GET', `${location.pathname}?date=${localDate}`, { target: 'main', select: 'main', swap: 'outerHTML' });
  }
});

const tooltipTriggerList = document.querySelectorAll('[data-bs-toggle="tooltip"]')
const tooltipList = [...tooltipTriggerList].map(tooltipTriggerEl => new bootstrap.Tooltip(tooltipTriggerEl))
