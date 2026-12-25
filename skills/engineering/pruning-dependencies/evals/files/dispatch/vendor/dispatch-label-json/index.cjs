module.exports = function formatLabel({ reference, recipient }) {
  return `${JSON.stringify({ type: 'dispatch-label', reference, recipient })}\n`;
};
