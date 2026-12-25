# Studio source export

`graph.json` is the resolver export for the whole workspace, including development tools. The production image installs both apps together, omitting only the `gallery:preview` declaration and its exclusive dependencies. The export includes stale lock records. No other declarations exist. All first-party calls and configuration follow. No installed modules, build outputs or timing measurements are available.

`gallery/tiles.js`:

```js
import { paint } from 'poster';
import { sanitise } from 'markup';

export function tile(record) {
  const rgb = record.rgb;
  if (!Array.isArray(rgb) || rgb.length !== 3 ||
      !rgb.every(n => Number.isInteger(n) && n >= 0 && n <= 255)) {
    throw new RangeError('invalid colour');
  }
  return { background: paint(rgb, { format: 'hex' }), html: sanitise(record.caption) };
}
```

`mail/theme.js`:

```js
import { asHex } from 'swatch';
export const DEFAULT_ACCENT = asHex([5, 15, 255]);
```

The gallery accepts JSON. The theme contract for both apps is `#` followed by six lowercase hexadecimal digits, preserving RGB order. Captions contain arbitrary user HTML. Rich text must survive under the existing element, attribute and URL allowlist. The server has no equivalent built-in HTML sanitiser. The development server discovers the required preview plugin through `gallery/dev.json`: `{"plugins":["preview"]}`.
