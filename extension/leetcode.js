// Runs on leetcode.com when the student presses "Save my LeetCode stats". It asks LeetCode, with
// the student's own signed-in session, for that same student's stats, and returns them to the
// popup, which sends them to their FindIntern server. Nothing else on the page is read.
(() => {
  // Keep in step with QUERY in backend/app/services/coding/leetcode.py (a test checks).
  const QUERY = `query findinternStats($username: String!) {
  matchedUser(username: $username) {
    username
    profile { ranking }
    submitStatsGlobal { acSubmissionNum { difficulty count } }
    tagProblemCounts {
      advanced { tagName problemsSolved }
      intermediate { tagName problemsSolved }
      fundamental { tagName problemsSolved }
    }
    userCalendar { submissionCalendar }
  }
  userContestRanking(username: $username) { rating attendedContestsCount topPercentage }
}`;

  async function graphql(query, variables) {
    const csrf = (document.cookie.match(/(?:^|; )csrftoken=([^;]+)/) || [])[1] || "";
    const res = await fetch("/graphql", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "x-csrftoken": csrf },
      body: JSON.stringify({ query, variables }),
    });
    if (!res.ok) throw new Error(`LeetCode answered ${res.status}. Reload the page and try again.`);
    const body = await res.json();
    if (body.errors && body.errors.length) throw new Error(body.errors[0].message || "LeetCode returned an error.");
    return body.data;
  }

  window.__findinternLeetCode = async () => {
    const me = await graphql("query { userStatus { username isSignedIn } }", {});
    const status = me && me.userStatus;
    if (!status || !status.isSignedIn || !status.username) throw new Error("Sign in to LeetCode first, then try again.");
    const data = await graphql(QUERY, { username: status.username });
    return { signed_in_as: status.username, data };
  };
})();
