export type Platform = "codeforces" | "atcoder" | "leetcode";

export const PLATFORMS: { key: Platform; name: string; hint: string; tile: string }[] = [
  { key: "codeforces", name: "Codeforces", hint: "Your handle, e.g. tourist", tile: "bg-[#1f8acb]" },
  { key: "atcoder", name: "AtCoder", hint: "Your username, e.g. chokudai", tile: "bg-[#222222]" },
  { key: "leetcode", name: "LeetCode", hint: "Your username", tile: "bg-[#ffa116]" },
];

export type CodingProfile = {
  platform: Platform;
  handle: string;
  url: string;
  verified: boolean;
  verify_code: string;
  verify_started_at: string | null;
  rating: number | null;
  max_rating: number | null;
  rank: string;
  solved_total: number;
  solved_by: Record<string, number>;
  contests: number;
  last_contest_at: string | null;
  target_rating: number | null;
  source: "api" | "extension";
  synced_at: string | null;
  sync_error: string;
  server_sync: boolean;
  resume_line: string;
  trend: { day: string; rating: number | null; solved_total: number }[];
};

export type TopicRow = {
  key: string;
  label: string;
  solved: number;
  weak: boolean;
  links: { label: string; url: string }[];
};

export type Practice = {
  profiles: CodingProfile[];
  this_week: number;
  goal: number | null;
  streak: number;
  active_days: number;
  calendar: { day: string; count: number }[];
  topics: TopicRow[];
};

export type Contest = { platform: string; name: string; start: string; duration_minutes: number; url: string };
