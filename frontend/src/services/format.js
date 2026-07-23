function formatDate(dateStr) {
  return new Date(dateStr).toLocaleDateString();
}

function formatDateTime(dateStr) {
  return new Date(dateStr).toLocaleString();
}

function formatTime(date) {
  return date.toLocaleTimeString();
}

export { formatDate, formatDateTime, formatTime };
