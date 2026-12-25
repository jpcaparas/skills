const decodeFormValue = require('form-value');
const config = require('../dispatch.config.json');
const formatLabel = require(config.labelFormatter);

function createLabel(body) {
  const fields = new Map();
  for (const field of body.split('&')) {
    const separator = field.indexOf('=');
    if (separator < 0) {
      throw new Error('Expected URL-encoded booking fields');
    }
    fields.set(
      decodeFormValue(field.slice(0, separator)),
      decodeFormValue(field.slice(separator + 1)),
    );
  }

  const reference = fields.get('reference');
  const recipient = fields.get('recipient');
  if (!reference || !recipient) {
    throw new Error('Booking requires reference and recipient');
  }
  return formatLabel({ reference, recipient });
}

if (require.main === module) {
  try {
    process.stdout.write(createLabel(process.argv[2] ?? ''));
  } catch (error) {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
  }
}

module.exports = { createLabel };
