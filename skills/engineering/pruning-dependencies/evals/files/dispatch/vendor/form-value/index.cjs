module.exports = function decodeFormValue(value) {
  return decodeURIComponent(value.replace(/\+/g, ' '));
};
