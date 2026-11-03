# FindIntern Autofill (browser extension)

Fills the answers FindIntern prepared, plus your tailored resume, into the application form you have open on Greenhouse, Lever or Ashby. **It never presses Submit**: you review the highlighted fields and submit yourself. That's also why it works on forms with bot protection: a person is doing the submitting.

## Install (Chrome, Edge, Brave)

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and choose this `extension/` folder.
3. In FindIntern, go to **Settings → Browser extension** and create a token.
4. Click the FindIntern icon in your browser toolbar, enter your FindIntern address (e.g. `http://localhost:3000`) and the token.

## Use

1. In FindIntern, press **Apply** on a match. Wait until the application shows the prepared answers.
2. Open the job's application form (the "Open the form" button).
3. Click the FindIntern icon → **Fill this form**. Filled fields get a green outline; questions only you can answer get an orange one.
4. Check everything, answer the orange ones, and press the form's **Submit**.
5. Click **I submitted it** so FindIntern records the application.

## Privacy

- The token is stored in the extension's local storage and sent only to your FindIntern address. Revoke it any time in Settings.
- The extension reads the page only when you click **Fill this form**, and only on the tab you're on.
- `extract_form.js` is the same field reader the FindIntern server uses (the tests keep the two identical).
