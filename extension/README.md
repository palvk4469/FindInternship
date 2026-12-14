# FindIntern Autofill (browser extension)

Fills the answers FindIntern prepared, plus your tailored resume, into the application form you have open on Greenhouse, Lever or Ashby. On Internshala and company career pages it fills your cover letter and the answers you saved. On any other application form, even one you found yourself, **Fill my details** fills your name, contact details, links, education, saved answers and resume in one click. **It never presses Submit**: you review the highlighted fields and submit yourself. That's also why it works on forms with bot protection: a person is doing the submitting.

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

## Any other application form

You don't need to press Apply in FindIntern first:

1. Open the job's application form, wherever you found it.
2. Click the FindIntern icon → **Fill my details**. It fills only empty boxes, from your FindIntern profile and the answers you saved, and attaches your resume (the one that fits the job best when FindIntern knows the listing).
3. Questions only you can answer ("Why do you want to work here?") get an orange outline. Answer them, check everything, and press the form's **Submit**.

Diversity questions (gender, race and the like) are set to "prefer not to say" when the form offers it.

## Internshala and other job sites

FindIntern can't submit on these sites, so you finish there, but you don't have to type the letter:

1. In FindIntern, press **Apply on Internshala** on a match. The listing opens.
2. Press Internshala's own **Apply** to open its application form.
3. Click the FindIntern icon → **Fill this form**. Your cover letter goes into "Why should you be hired for this role?", and questions you answered before on other forms are filled the same way. Anything left gets an orange outline.
4. Read it through and press the site's **Submit**. Then **I submitted it**.

If the page's address doesn't name the internship, the extension lists your open Internshala applications so you can pick the right one. If it can't find the cover letter box, click into the box and press **Fill this form** again.

The extension doesn't run on Indeed or LinkedIn: their terms forbid tools that fill their forms. Copy your cover letter from FindIntern there instead.

## Save your LeetCode stats

LeetCode has no public API, so FindIntern doesn't fetch it from the server. Instead:

1. Open leetcode.com and make sure you're signed in.
2. Click the FindIntern icon → **Save my LeetCode stats**.

The extension asks LeetCode for your own solved counts, topics, contest rating and calendar, using your sign-in, and sends them to your FindIntern server. They appear on the **Practice** page, marked as verified because only you can be signed in as you. Press it again whenever you want them refreshed.

## Privacy

- On the FindIntern site only, `connect.js` tells the page the extension is installed and accepts a token from that same page when you press **Connect the extension**. It doesn't read or change anything on the page.
- The token is stored in the extension's local storage and sent only to your FindIntern address. Revoke it any time in Settings.
- The extension reads the page only when you click **Fill this form** or **Save my LeetCode stats**, and only on the tab you're on. On LeetCode it reads only your own stats.
- For an application you started in FindIntern, on Internshala and other job sites, it only writes your own letter and answers into the form you opened, and sends nothing from the page to FindIntern.
- When there's no prepared application, it reads the form's questions and choices (never what you typed) and sends them to your FindIntern server to work out your answers. This happens only when you click the icon on that page. No AI is used for it.
- `extract_form.js` is the same field reader the FindIntern server uses (the tests keep the two identical).
