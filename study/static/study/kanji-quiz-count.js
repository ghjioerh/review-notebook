const quizCountDialog = document.getElementById('quiz-count-dialog');
if (typeof quizCountDialog.showModal === 'function') {
  quizCountDialog.showModal();
  document.getElementById('quiz-count-notice').hidden = true;
}
