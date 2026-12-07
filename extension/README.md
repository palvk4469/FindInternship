# FindIntern Autofill (browser extension)

Fills the answers FindIntern prepared, plus your tailored resume, into the application form you have open on Greenhouse, Lever or Ashby. **It never presses Submit**: you review the highlighted fields and submit yourself. That's also why it works on forms with bot protection: a person is doing the submitting.

## Install (Chrome, Edge, Brave)

1. Download `findintern-extension.zip` from FindIntern (**Settings → Extension**, or `/findintern-extension.zip` on your FindIntern address) and unzip it.
2. Open `chrome://extensions` and turn on **Developer mode**.
3. Click **Load unpacked** and choose the unzipped `findintern-extension` folder.
4. Reload FindIntern's **Settings → Extension** page and press **Connect the extension**. That's it: the page hands the extension a token for your account.
5. Pin the FindIntern icon from the puzzle-piece menu so it stays in your toolbar.

To connect by hand instead (for example to a FindIntern on another address), create a token on the same page, click the FindIntern icon, enter the address and paste the token.

After changing anything in this folder, run `scripts/pack-extension.sh` to rebuild the download.

## Use

1. In FindIntern, press **Apply** on a match. Wait until the application shows the prepared answers.
2. Open the job's application form (the "Open the form" button).
3. Click the FindIntern icon → **Fill this form**. Filled fields get a green outline; questions only you can answer get an orange one.
4. Check everything, answer the orange ones, and press the form's **Submit**.
5. Click **I submitted it** so FindIntern records the application.

## Save your LeetCode stats

LeetCode has no public API, so FindIntern doesn't fetch it from the server. Instead:

1. Open leetcode.com and make sure you're signed in.
2. Click the FindIntern icon → **Save my LeetCode stats**.

The extension asks LeetCode for your own solved counts, topics, contest rating and calendar, using your sign-in, and sends them to your FindIntern server. They appear on the **Practice** page, marked as verified because only you can be signed in as you. Press it again whenever you want them refreshed.

## Privacy

- On the FindIntern site only, `connect.js` tells the page the extension is installed and accepts a token from that same page when you press **Connect the extension**. It doesn't read or change anything on the page.
- The token is stored in the extension's local storage and sent only to your FindIntern address. Revoke it any time in Settings.
- The extension reads the page only when you click **Fill this form** or **Save my LeetCode stats**, and only on the tab you're on. On LeetCode it reads only your own stats.
- `extract_form.js` is the same field reader the FindIntern server uses (the tests keep the two identical).
