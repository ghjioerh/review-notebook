if (navigator.clipboard?.writeText) {
  for (const button of document.querySelectorAll('[data-copy-log]')) {
    const text = document.getElementById(button.dataset.copyLog);
    const status = button.parentElement.querySelector('[role="status"]');
    button.hidden = false;
    button.addEventListener('click', async () => {
      status.textContent = '';
      try {
        await navigator.clipboard.writeText(text.textContent);
        status.textContent = '원문을 복사했어요.';
      } catch {
        status.textContent = '복사가 안 됐어요. 원문을 선택해서 복사해 주세요.';
      }
    });
  }
}
