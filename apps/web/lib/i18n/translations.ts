import type { T } from "./locale-context";

/** Navigation labels */
export const nav = {
  home: { ja: "ホーム", en: "Home" } satisfies T,
  myNetwork: { ja: "マイネットワーク", en: "My Network" } satisfies T,
  teamDesign: { ja: "チーム設計", en: "Team Design" } satisfies T,
  governance: { ja: "監査と機能の状態", en: "Audit & features" } satisfies T,
  administration: { ja: "環境と設定", en: "Environment" } satisfies T,
  growthStudio: { ja: "成長のスタジオ", en: "Growth Studio" } satisfies T,
  learningJournal: {
    ja: "学びのジャーナル",
    en: "Learning Journal",
  } satisfies T,
  teamContext: { ja: "チーム・案件", en: "Team Context" } satisfies T,
  tciAssets: { ja: "使える資産", en: "Asset library" } satisfies T,
  decisionFlow: { ja: "判断・業務継続", en: "Decision Flow" } satisfies T,
  dfiAnalytics: {
    ja: "判断の流れの集計",
    en: "Decision flow analysis",
  } satisfies T,
  dfiContinuity: {
    ja: "判断待ちの間の業務",
    en: "Work while waiting",
  } satisfies T,
  dfiPolicies: {
    ja: "判断の規則と委任",
    en: "Rules and delegation",
  } satisfies T,
  connect: { ja: "関係を深める", en: "Connect" } satisfies T,
  communication: { ja: "伝え方の下書き", en: "Message draft" } satisfies T,
  aiReview: { ja: "AI の出力の見直し", en: "AI output review" } satisfies T,
  workDesign: { ja: "仕事の分け方", en: "Work design" } satisfies T,
  ruleEvolution: { ja: "ルールの見直し", en: "Rule review" } satisfies T,
  leadership: { ja: "リーダーの準備", en: "Lead preparation" } satisfies T,
  collaboration: { ja: "協働", en: "Collaboration" } satisfies T,
  scout: { ja: "スカウト", en: "Scout" } satisfies T,
  networkHealth: { ja: "ネットワーク状態", en: "Network Health" } satisfies T,
  settings: { ja: "公開・設定", en: "Privacy & Settings" } satisfies T,
  privacy: { ja: "公開範囲と同意", en: "Sharing & consent" } satisfies T,
  recommendations: { ja: "おすすめ", en: "Recommendations" } satisfies T,
  discovery: { ja: "人・知識を探す", en: "Discovery" } satisfies T,
  groupWorkspace: { ja: "ワークスペース", en: "Workspace" } satisfies T,
  groupDiscover: { ja: "つながりを探す", en: "Discover" } satisfies T,
  groupEnablement: { ja: "チームづくり", en: "Enablement" } satisfies T,
  groupPreferences: { ja: "設定", en: "Preferences" } satisfies T,
  menuOpen: { ja: "メニューを開く", en: "Open menu" } satisfies T,
  menuClose: { ja: "メニューを閉じる", en: "Close menu" } satisfies T,
};

/** The strip on every screen: what this build is and is not. */
export const shell = {
  banner: {
    ja: "合成データ / Shadow Mode / 正式な社内システム未接続",
    en: "Synthetic data / Shadow Mode / Not connected to official company systems",
  } satisfies T,
};

/** Sign-in button in the rail (only when this deployment signs people in) */
export const session = {
  login: { ja: "ログイン", en: "Sign in" } satisfies T,
  logout: { ja: "ログアウト", en: "Sign out" } satisfies T,
  dismiss: { ja: "閉じる", en: "Close" } satisfies T,
  denied: {
    ja: "ログインが取り消されました。",
    en: "Sign-in was cancelled.",
  } satisfies T,
  state: {
    ja: "ログインを完了できませんでした。もう一度お試しください。",
    en: "Sign-in could not be completed. Please try again.",
  } satisfies T,
  exchange: {
    ja: "ログインできませんでした。時間をおいて、もう一度お試しください。",
    en: "Sign-in failed. Please try again in a little while.",
  } satisfies T,
};

/** Home screen */
export const home = {
  kicker: { ja: "HOME", en: "HOME" } satisfies T,
  greeting: { ja: "おかえりなさい", en: "Welcome back" } satisfies T,
  subtitle: {
    ja: "今週、つながりを育てておきたい人がいます。",
    en: "People worth connecting with this week.",
  } satisfies T,
  privateLabel: { ja: "プライベート表示", en: "Private" } satisfies T,
  loading: {
    ja: "つながりを整理しています",
    en: "Analyzing your network…",
  } satisfies T,
  error: {
    ja: "読み込みに失敗しました。ページを更新してください。",
    en: "Failed to load. Please refresh the page.",
  } satisfies T,
  feedbackFailed: {
    ja: "保存できませんでした。もう一度お試しください。",
    en: "Could not save that. Please try again.",
  } satisfies T,
  recommendationsError: {
    ja: "おすすめを読み込めませんでした。おすすめが無いという意味ではありません。ほかの欄は、それぞれ読み込んでいます。",
    en: "Could not load the suggestions. It does not mean there are none. The other parts of this page load on their own.",
  } satisfies T,
  retry: { ja: "もう一度読み込む", en: "Try again" } satisfies T,

  // Section headings
  rampSection: { ja: "まずつながりたい人", en: "Start connecting" } satisfies T,
  reconnectSection: {
    ja: "再びつながりたい人",
    en: "Reconnect",
  } satisfies T,
  discoverSection: {
    ja: "新しくつながれそうな人",
    en: "Discover",
  } satisfies T,
  investSection: {
    ja: "関係を育てておくと良さそうな人",
    en: "Nurture",
  } satisfies T,
  gapsSection: {
    ja: "ネットワークのギャップ",
    en: "Network gaps",
  } satisfies T,
  insightsSection: { ja: "気づき", en: "Insights" } satisfies T,
  updatesSection: { ja: "最近の動き", en: "Recent activity" } satisfies T,
  actionsSection: {
    ja: "おすすめアクション",
    en: "Suggested actions",
  } satisfies T,

  // Cards / actions
  evidence: { ja: "根拠：", en: "Why:" } satisfies T,
  commonPoints: { ja: "共通点：", en: "In common:" } satisfies T,
  deepRelation: {
    ja: "以前、深い関係でした",
    en: "Strong past connection",
  } satisfies T,
  noContact: {
    ja: "接点の記録なし",
    en: "No contact recorded",
  } satisfies T,
  hint: {
    ja: "→ メッセージ → 情報交換",
    en: "→ Message → Knowledge share",
  } satisfies T,
  viewGraph: { ja: "グラフで確認", en: "View in graph" } satisfies T,
  viewGraphArrow: { ja: "グラフで確認 →", en: "View in graph →" } satisfies T,
  contactedBtn: { ja: "連絡済み", en: "Contacted" } satisfies T,
  laterBtn: { ja: "後で", en: "Later" } satisfies T,
  contactedTitle: {
    ja: "連絡済み（28日間非表示）",
    en: "Contacted (hide 28 days)",
  } satisfies T,
  laterTitle: {
    ja: "後で（60日間非表示）",
    en: "Later (hide 60 days)",
  } satisfies T,
  dismissTitle: {
    ja: "今はいい（28日間非表示）",
    en: "Not now (hide 28 days)",
  } satisfies T,
  noContactYet: {
    ja: "まだ接点はありません。気軽に見てみましょう。",
    en: "No connection yet. Feel free to explore.",
  } satisfies T,
  relationShallow: {
    ja: "関係はまだ浅い段階です。",
    en: "This relationship is still early.",
  } satisfies T,
  noSuggestions: {
    ja: "現時点では特にご提案できる相手がいません。",
    en: "No suggestions at this time.",
  } satisfies T,
  recordTip: {
    ja: "接点を記録することで、より良いご提案ができるようになります。",
    en: "Recording interactions improves future suggestions.",
  } satisfies T,
  seeAll: {
    ja: "すべての動きを見る →",
    en: "See all activity →",
  } satisfies T,
  seeDetails: { ja: "詳細を見る →", en: "See details →" } satisfies T,
  openNetwork: {
    ja: "マイネットワークを開く",
    en: "Open My Network",
  } satisfies T,

  // Insight card
  insightLabel: {
    ja: "ネットワークインサイト",
    en: "Network insights",
  } satisfies T,
  insightHeading: {
    ja: "あなたのネットワークインサイト",
    en: "Your network insights",
  } satisfies T,
  insightActivePrefix: {
    ja: "アクティブなつながりは",
    en: "You have",
  } satisfies T,
  insightActiveSuffix: {
    ja: "人です。",
    en: "active connections.",
  } satisfies T,
  insightTip: {
    ja: "定期的に交流しているつながりの状況を把握しましょう。",
    en: "Keep track of who you're regularly engaging with.",
  } satisfies T,
  activeLabel: { ja: "アクティブ", en: "Active" } satisfies T,
  dormantLabel: { ja: "休眠中", en: "Dormant" } satisfies T,
  checkRamp: {
    ja: "ランプを確認する →",
    en: "Check Network Ramp →",
  } satisfies T,

  // Value ledger
  ledgerLabel: {
    ja: "行動の成果（Value Ledger）",
    en: "Action record (Value Ledger)",
  } satisfies T,
  ledgerHeading: {
    ja: "あなたの行動の記録",
    en: "Your action record",
  } satisfies T,
  aiNote: {
    ja: "「連絡済み」を記録すると、行動の効果を追跡できます。AIは選択肢を提示するだけ — 行動したのはあなた自身です。",
    en: "Recording contacts lets you track your impact. AI only suggests options — the action is yours.",
  } satisfies T,
};

/** Recommended actions — Accenture Japan-appropriate */
export const recommendedActions = (locale: "ja" | "en") =>
  [
    {
      emoji: "💬",
      title:
        locale === "ja"
          ? "コレーグに声をかけてみる"
          : "Reach out to a colleague",
      desc:
        locale === "ja"
          ? "プロジェクトを超えたつながりを育てましょう。"
          : "Build connections beyond your current project.",
    },
    {
      emoji: "🔍",
      title: locale === "ja" ? "スキルを公開してみる" : "Share your expertise",
      desc:
        locale === "ja"
          ? "スカウト機能で見つけてもらいやすくなります。"
          : "Make it easier for colleagues to find you.",
    },
    {
      emoji: "👤",
      title:
        locale === "ja" ? "プロフィールを充実させる" : "Complete your profile",
      desc:
        locale === "ja"
          ? "最新の経験を反映させて、発見されやすくなりましょう。"
          : "Keep your experience current to attract new connections.",
    },
  ] as const;

/** Network Ramp screen */
export const ramp = {
  loadFailed: {
    ja: "読み込めませんでした。提案が無いという意味ではありません。",
    en: "Could not load this. It does not mean there is nothing to suggest.",
  } satisfies T,
  retry: { ja: "もう一度読み込む", en: "Try again" } satisfies T,
  kicker: { ja: "NETWORK RAMP", en: "NETWORK RAMP" } satisfies T,
  title: {
    ja: "ネットワークを育てましょう",
    en: "Build your network",
  } satisfies T,
  loading: {
    ja: "ネットワークを分析しています",
    en: "Analyzing your network…",
  } satisfies T,
  section: { ja: "まずつながりたい人", en: "Start connecting" } satisfies T,
  empty: {
    ja: "現在、ご提案できる相手がいません。",
    en: "No suggestions at this time.",
  } satisfies T,
  emptyTip: {
    ja: "接点を記録することで、より良いご提案ができるようになります。",
    en: "Recording interactions improves future suggestions.",
  } satisfies T,
};

/** Scout screen */
export const scout = {
  loadFailed: {
    ja: "読み込めませんでした。結果が 0 件だったのではありません。",
    en: "Could not load this. It does not mean there were no results.",
  } satisfies T,
  retry: { ja: "もう一度読み込む", en: "Try again" } satisfies T,
  kicker: { ja: "SCOUT", en: "SCOUT" } satisfies T,
  heading: {
    ja: "スキルでメンバーを探す",
    en: "Find members by skill",
  } satisfies T,
  subheading: {
    ja: "公開設定したスキルを持つメンバーを検索できます。スキルの公開は設定ページでオプトインできます。",
    en: "Search for members who have opted to share their skills. You can opt in from the Settings page.",
  } satisfies T,
  placeholder: {
    ja: "スキル名で検索…",
    en: "Search by skill name…",
  } satisfies T,
  selectLabel: { ja: "スキルを選択", en: "Select a skill" } satisfies T,
  candidatesLabel: { ja: "スキル候補", en: "Skill candidates" } satisfies T,
  publicSkillsLabel: { ja: "公開スキル", en: "Public skills" } satisfies T,
  searching: { ja: "検索中…", en: "Searching…" } satisfies T,
  prompt: {
    ja: "スキルを選択すると、そのスキルを公開中のメンバーが表示されます。",
    en: "Select a skill to see members who have made it public.",
  } satisfies T,
  noResults: {
    ja: "を公開しているメンバーはまだいません。",
    en: "No members have made this skill public yet.",
  } satisfies T,
  resultCount: {
    ja: "人が",
    en: " member(s) have made",
  } satisfies T,
  resultCountSuffix: {
    ja: "を公開中",
    en: "public",
  } satisfies T,
};

/** Settings screen */
export const settings = {
  kicker: { ja: "SETTINGS", en: "SETTINGS" } satisfies T,
  heading: { ja: "設定", en: "Settings" } satisfies T,
  pageHeading: { ja: "プロフィール設定", en: "Profile settings" } satisfies T,
  subtitle: {
    ja: "スキルを登録すると、より精度の高いつながりの提案を受けられます。",
    en: "Adding skills helps us suggest more relevant connections.",
  } satisfies T,
  profileSection: { ja: "基本情報", en: "Basic info" } satisfies T,
  skillsSection: { ja: "登録スキル", en: "Your skills" } satisfies T,
  skillsSectionFull: {
    ja: "スキル（自己申告）",
    en: "Skills (self-reported)",
  } satisfies T,
  skillsDesc: {
    ja: "登録したスキルはレコメンドの精度向上に使われます。公開に設定したスキルはスカウトページで他のメンバーから検索できます（Layer B）。",
    en: "Registered skills improve recommendation accuracy. Public skills can be found by other members on the Scout page.",
  } satisfies T,
  noSkills: {
    ja: "まだスキルが登録されていません。",
    en: "No skills registered yet.",
  } satisfies T,
  skillsListLabel: {
    ja: "登録済みスキル",
    en: "Registered skills",
  } satisfies T,
  addSkill: { ja: "スキルを追加", en: "Add skill" } satisfies T,
  addSkillPlaceholder: {
    ja: "スキル名を入力…",
    en: "Enter skill name…",
  } satisfies T,
  addSkillSearch: {
    ja: "スキルを検索して追加…",
    en: "Search to add a skill…",
  } satisfies T,
  addableSkillsLabel: {
    ja: "追加できるスキル",
    en: "Skills you can add",
  } satisfies T,
  addHint: {
    ja: "スキルを選択すると即座に登録されます。公開/非公開は各スキルのボタンで切り替えられます。",
    en: "Selecting a skill registers it immediately. Toggle public/private using each skill's button.",
  } satisfies T,
  makePublic: { ja: "公開", en: "Public" } satisfies T,
  makePrivate: { ja: "非公開", en: "Private" } satisfies T,
  makePublicTitle: {
    ja: "公開中（クリックで非公開）",
    en: "Public (click to make private)",
  } satisfies T,
  makePrivateTitle: {
    ja: "非公開（クリックで公開）",
    en: "Private (click to make public)",
  } satisfies T,
  windowLabelPrefix: { ja: "過去", en: "Past " } satisfies T,
  windowLabelSuffix: { ja: "日間", en: " days" } satisfies T,
  profileViewsSection: {
    ja: "プロフィール閲覧履歴",
    en: "Profile view history",
  } satisfies T,
  profileViewsDesc: {
    ja: "あなたのプロフィールを閲覧したメンバーの履歴です。この情報はあなただけが閲覧できます。同一メンバーの閲覧は最新の1件のみ表示されます。",
    en: "History of members who viewed your profile. Visible only to you. Multiple views by the same member show only the most recent.",
  } satisfies T,
  profileViewsSharingLabel: {
    ja: "プロフィールの閲覧を、お互いに見えるようにする",
    en: "Let profile views be visible between people who both agree",
  } satisfies T,
  profileViewsSharingDesc: {
    ja: "オンにすると、同じくオンにしているメンバーとのあいだでだけ、閲覧が記録されます。あなたのプロフィールを見た人は、あなたにだけ表示されます。あなたが相手のプロフィールを見たことも、相手がオンのときは相手に表示されます。どちらかがオフなら、何も記録されません。評価や配置には使われません。",
    en: "When on, views are recorded only between people who have both turned it on. Who viewed your profile is shown to you alone, and your views of their profile are shown to them when they have it on. If either side is off, nothing is recorded. Never used for evaluation or placement.",
  } satisfies T,
  profileViewsSharingStopNote: {
    ja: "オフにすると、これまでの閲覧の記録は、あなたが見たものも、見られたものも、すべて消えます。",
    en: "Turning it off erases every recorded view, both the ones you made and the ones you received.",
  } satisfies T,
  profileViewsOffNote: {
    ja: "オフです。閲覧は、あなたからも相手からも記録されません。",
    en: "Off. No views are recorded, in either direction.",
  } satisfies T,
  profileViewsSharingError: {
    ja: "設定を変更できませんでした。",
    en: "Could not change the setting.",
  } satisfies T,
  noViewers: {
    ja: "まだ閲覧されていません。",
    en: "No views yet.",
  } satisfies T,
  noViewsHistory: {
    ja: "まだ閲覧履歴がありません。",
    en: "No view history yet.",
  } satisfies T,
  privacyNote: {
    ja: "登録したスキルはあなた自身のレコメンド改善にのみ使用されます。公開スキルはスカウト検索に表示されます。管理職・HRへの集計は行われません（HC-R1）。",
    en: "Your skills are used solely to improve your own recommendations. Public skills appear in Scout search. No aggregation is shared with managers or HR (HC-R1).",
  } satisfies T,
};

/** Time formatting */
export const time = {
  now: { ja: "今", en: "just now" } satisfies T,
  today: { ja: "今日", en: "Today" } satisfies T,
  yesterday: { ja: "昨日", en: "Yesterday" } satisfies T,
  hoursAgo: { ja: "時間前", en: "h ago" } satisfies T,
  daysAgo: { ja: "日前", en: "d ago" } satisfies T,
  monthsAgo: { ja: "ヶ月前", en: "mo ago" } satisfies T,
  weeksAgo: { ja: "週間前", en: "wk ago" } satisfies T,
  yearsAgo: { ja: "年以上前", en: "yr+ ago" } satisfies T,
  monthsBefore: { ja: "ヶ月ぶり", en: "months later" } satisfies T,
  yearsBefore: { ja: "年ぶり", en: "years later" } satisfies T,
};

/** Connect screen */
export const connect = {
  loadFailed: {
    ja: "読み込めませんでした。結果が 0 件だったのではありません。",
    en: "Could not load this. It does not mean there were no results.",
  } satisfies T,
  retry: { ja: "もう一度読み込む", en: "Try again" } satisfies T,
  kicker: { ja: "CONNECT", en: "CONNECT" } satisfies T,
  heading: {
    ja: "関係を深めたい人を探す",
    en: "Find people to connect with",
  } satisfies T,
  desc: {
    ja: "スキル領域を選ぶと、接点を作るべき人を3段階で表示します。",
    en: "Select a skill area to see people worth connecting with, ranked in 3 tiers.",
  } satisfies T,
  skillLabel: { ja: "スキル領域を選ぶ", en: "Select a skill area" } satisfies T,
  skillPlaceholder: {
    ja: "— スキルを選択してください —",
    en: "— Please select a skill —",
  } satisfies T,
  empty: {
    ja: "スキルを選ぶと、関係を深めたい人が表示されます。",
    en: "Select a skill to see people you could connect with.",
  } satisfies T,
  loading: { ja: "候補を探しています…", en: "Finding candidates…" } satisfies T,
  loadingLabel: {
    ja: "候補を探しています",
    en: "Finding candidates",
  } satisfies T,
  noResults: {
    ja: "条件に合う候補が見つかりませんでした。",
    en: "No candidates found for this skill.",
  } satisfies T,
  profileLink: { ja: "プロフィールを見る", en: "View profile" } satisfies T,
  recordLink: { ja: "接点を記録 →", en: "Record contact →" } satisfies T,
  directLabel: {
    ja: "直接声をかけられる",
    en: "Reach out directly",
  } satisfies T,
  directDesc: {
    ja: "すでに信頼関係があります。",
    en: "You already have a trusting relationship.",
  } satisfies T,
  introLabel: {
    ja: "紹介経由でつながれる",
    en: "Connect via introduction",
  } satisfies T,
  introDesc: {
    ja: "共通のつながりから紹介してもらえる可能性があります。",
    en: "A mutual connection may be able to introduce you.",
  } satisfies T,
  nurtureLabel: {
    ja: "今から育てたい関係",
    en: "Nurture this relationship",
  } satisfies T,
  nurtureDesc: {
    ja: "スキルが合致しています。今のうちに接点を作っておきましょう。",
    en: "Skills align. Build a connection while you can.",
  } satisfies T,
};

/** People search component */
export const peopleSearch = {
  label: { ja: "人を検索", en: "Search for people" } satisfies T,
  placeholder: {
    ja: "名前・役割・スキルで検索",
    en: "Search by name, role, or skill",
  } satisfies T,
  searching: { ja: "検索中", en: "Searching" } satisfies T,
  error: {
    ja: "検索できませんでした。もう一度お試しください。",
    en: "Search failed. Please try again.",
  } satisfies T,
  noResults: {
    ja: "一致する人が見つかりませんでした。",
    en: "No matching people found.",
  } satisfies T,
  resultsLabel: { ja: "人の検索結果", en: "Search results" } satisfies T,
  limitedProfile: {
    ja: "プロフィール情報は限定的です",
    en: "Limited profile information",
  } satisfies T,
};

/** Network Health screen */
export const health = {
  retry: { ja: "もう一度読み込む", en: "Try again" } satisfies T,
  kicker: { ja: "NETWORK HEALTH", en: "NETWORK HEALTH" } satisfies T,
  heading: { ja: "ネットワーク状況", en: "Network health" } satisfies T,
  loading: {
    ja: "ネットワーク状況を集計しています",
    en: "Aggregating your network health…",
  } satisfies T,
  error: {
    ja: "データを取得できませんでした。再度お試しください。",
    en: "Failed to load data. Please try again.",
  } satisfies T,
  disclaimer: {
    ja: "これはあなた自身の状況把握のための参考情報です。接点の多寡がその人の価値を示すものではありません。",
    en: "This is reference information for your own awareness. Connection count does not reflect your value.",
  } satisfies T,
  totalLabel: { ja: "総コネクション数", en: "Total connections" } satisfies T,
  totalSub: {
    ja: "把握しているつながりの全体数",
    en: "All connections tracked",
  } satisfies T,
  activeLabel: {
    ja: "アクティブな関係",
    en: "Active relationships",
  } satisfies T,
  activeSub: {
    ja: "定期的に交流しているつながり",
    en: "Connections with regular interaction",
  } satisfies T,
  closeLabel: { ja: "深いつながり", en: "Close connections" } satisfies T,
  closeSub: {
    ja: "特に親密な関係（CLOSEステート）",
    en: "Particularly close relationships (CLOSE state)",
  } satisfies T,
  dormantLabel: { ja: "休眠中", en: "Dormant" } satisfies T,
  dormantSub: {
    ja: "しばらく接点のなかったつながり",
    en: "Connections without recent interaction",
  } satisfies T,
  weakLabel: { ja: "浅い繋がり", en: "Weak ties" } satisfies T,
  weakSub: {
    ja: "これから深まる可能性があるつながり",
    en: "Connections with potential to grow",
  } satisfies T,
  reconnectLabel: { ja: "再接触の目安", en: "Reconnect due" } satisfies T,
  reconnectSub: {
    ja: "60日以上接点がなく、再接続の候補になりうる関係（参考）",
    en: "Lapsed relationships with no contact for 60+ days that a reconnect suggestion could offer (reference)",
  } satisfies T,
  renewalLabel: { ja: "最近の再活性化", en: "Recent renewals" } satisfies T,
  renewalSub: {
    ja: "過去30日間に再びつながった関係（アクティブには含めません）",
    en: "Reconnected in the past 30 days (not counted as active)",
  } satisfies T,
  activeRatioLabel: {
    ja: "アクティブな関係",
    en: "Active relationships",
  } satisfies T,
  activeRatioSub: {
    ja: "活発・親密の関係の数 / 総数（再会は含めません）",
    en: "Active or close relationships / all (met-again not included)",
  } satisfies T,
  strengthCardLabel: {
    ja: "平均的な関係の充実度",
    en: "Avg. relationship quality",
  } satisfies T,
  strengthCardSub: {
    ja: "接点の質・量・多様性から算出した参考値",
    en: "Reference value from quality, frequency, and diversity",
  } satisfies T,
  reciprocityCardLabel: { ja: "双方向性", en: "Reciprocity" } satisfies T,
  reciprocityCardSub: {
    ja: "どちらからも働きかけがあるか",
    en: "Whether both sides initiate",
  } satisfies T,
  channelCardLabel: { ja: "接点の多様性", en: "Channel diversity" } satisfies T,
  channelCardSub: {
    ja: "デジタル＋対面の両方で接点があるか",
    en: "Whether you have both digital and in-person contacts",
  } satisfies T,
  strengthGood: { ja: "良好", en: "Good" } satisfies T,
  strengthOk: { ja: "普通", en: "OK" } satisfies T,
  strengthLow: { ja: "確認中", en: "Checking" } satisfies T,
  reciprocityGood: { ja: "バランス良好", en: "Well balanced" } satisfies T,
  reciprocityOk: { ja: "普通", en: "OK" } satisfies T,
  reciprocityLow: { ja: "片方向が多め", en: "Mostly one-way" } satisfies T,
  channelHigh: { ja: "デジタル＋対面", en: "Digital + in-person" } satisfies T,
  channelMid: { ja: "一部対面あり", en: "Some in-person" } satisfies T,
  channelLow: { ja: "主にデジタル", en: "Mostly digital" } satisfies T,
};

/** The work hub at the top of the home screen */
export const workHub = {
  heading: { ja: "My Work Hub", en: "My Work Hub" } satisfies T,
  subtitle: {
    ja: "仕事を前に進めるための、いまの状況です。各カードは、それぞれの画面の情報を、別々に読んでいます。",
    en: "Where your work stands. Each card reads its own screen's information separately.",
  } satisfies T,
  project: { ja: "案件", en: "Project" } satisfies T,
  retry: { ja: "もう一度読み込む", en: "Try again" } satisfies T,
  loading: { ja: "読み込み中…", en: "Loading…" } satisfies T,
  open: { ja: "開く", en: "Open" } satisfies T,
  unconfirmed: { ja: "情報未確認", en: "Not confirmed" } satisfies T,

  missionTitle: { ja: "今日のミッション", en: "Today's mission" } satisfies T,
  missionRole: { ja: "あなたの役割", en: "Your role" } satisfies T,
  missionSource: { ja: "出典", en: "Source" } satisfies T,
  missionNone: {
    ja: "参画中の案件が、まだありません。案件の情報が登録されると、ここに目的と役割が出ます。",
    en: "You are not on a project yet. Its purpose and your role appear here once it is registered.",
  } satisfies T,
  missionError: {
    ja: "案件の情報を読み込めませんでした。",
    en: "The project information could not be loaded.",
  } satisfies T,
  missionDisabled: {
    ja: "この環境では、チーム・案件の機能は有効になっていません。",
    en: "Team Context is not turned on in this environment.",
  } satisfies T,

  actionsTitle: { ja: "次の行動", en: "Next actions" } satisfies T,
  actionsHint: {
    ja: "期限のあるものを先に、あとは元の画面の順に並べています。人を並べてはいません。",
    en: "Items with a due date come first, then the order of the screen they came from. No person is ranked.",
  } satisfies T,
  actionsNone: {
    ja: "いま、あなたの対応を待っている項目はありません。",
    en: "Nothing is waiting for you right now.",
  } satisfies T,
  actionsPartial: {
    ja: "一部の情報を読み込めませんでした。表示している項目だけが、すべてではありません。",
    en: "Some information could not be loaded. What is shown may not be everything.",
  } satisfies T,
  actionsDisabled: {
    ja: "チーム・案件と判断フローが、どちらも有効ではないため、ここに出す項目がありません。",
    en: "Neither Team Context nor Decision Flow is turned on, so there is nothing to list.",
  } satisfies T,
  actionsStillLoading: {
    ja: "ほかの情報を読み込み中です。項目が増えることがあります。",
    en: "Other information is still loading. More items may appear.",
  } satisfies T,
  actionsMore: {
    ja: "ほかにも、各画面に待っている項目があります",
    en: "More items are waiting on their own screens",
  } satisfies T,
  dismiss: { ja: "見送る", en: "Set aside" } satisfies T,
  dismissedNote: {
    ja: "見送った項目は、このブラウザにだけ印が残り、30 日たつと戻ります。",
    en: "Set-aside items are marked in this browser only and return after 30 days.",
  } satisfies T,
  restore: { ja: "戻す", en: "Bring back" } satisfies T,
  dismissedCount: { ja: "見送った項目", en: "Set aside" } satisfies T,
  overdue: { ja: "期限超過", en: "Overdue" } satisfies T,
  due: { ja: "期限", en: "Due" } satisfies T,
  kindDecision: { ja: "判断", en: "Decision" } satisfies T,
  kindReading: { ja: "必読", en: "Must read" } satisfies T,
  reasonReview: {
    ja: "あなたのレビューを待っています",
    en: "Waiting for your review",
  } satisfies T,
  reasonInfo: {
    ja: "追加の情報を求められています",
    en: "More information was asked of you",
  } satisfies T,
  reasonDraft: {
    ja: "下書きのままです（未提出）",
    en: "Still a draft (not submitted)",
  } satisfies T,
  reasonMustRead: {
    ja: "案件の必読資料です",
    en: "Required reading for the project",
  } satisfies T,

  contextTitle: { ja: "チーム・案件", en: "Team Context" } satisfies T,
  contextMustRead: { ja: "必読資料", en: "Must-read items" } satisfies T,
  contextUnconfirmed: {
    ja: "情報未確認の項目",
    en: "Not confirmed",
  } satisfies T,
  contextOpen: {
    ja: "チーム・案件を開く",
    en: "Open Team Context",
  } satisfies T,

  decisionTitle: { ja: "判断・業務継続", en: "Decision Flow" } satisfies T,
  decisionToReview: {
    ja: "あなたのレビュー待ち",
    en: "Waiting for your review",
  } satisfies T,
  decisionMine: {
    ja: "あなたの依頼（進行中）",
    en: "Your open requests",
  } satisfies T,
  decisionOverdue: { ja: "期限超過", en: "Overdue" } satisfies T,
  decisionNote: {
    ja: "期限を過ぎても、承認になるわけではありません。",
    en: "Passing the due date is not an approval.",
  } satisfies T,
  decisionOpen: {
    ja: "判断・業務継続を開く",
    en: "Open Decision Flow",
  } satisfies T,
  decisionError: {
    ja: "判断の依頼を読み込めませんでした。",
    en: "Decision requests could not be loaded.",
  } satisfies T,
  decisionDisabled: {
    ja: "この環境では、判断フローは有効になっていません。",
    en: "Decision Flow is not turned on in this environment.",
  } satisfies T,

  networkTitle: { ja: "つながり", en: "Network" } satisfies T,
  networkHint: {
    ja: "あなた自身のつながりは、下に続くおすすめや動きにあります。ほかの人には見えません。",
    en: "Your own connections continue below, in recommendations and updates. No one else can see them.",
  } satisfies T,
  networkLinkNetwork: { ja: "マイネットワーク", en: "My Network" } satisfies T,
  networkLinkDiscovery: {
    ja: "人・知識を探す",
    en: "Find people and knowledge",
  } satisfies T,
  networkLinkConnect: {
    ja: "関係を深める",
    en: "Deepen a relationship",
  } satisfies T,
};

/** Sharing and consent: what is visible to whom, for what, until when. Read from what exists. */
export const privacy = {
  kicker: {
    ja: "PRIVACY · 公開範囲と同意",
    en: "PRIVACY · SHARING & CONSENT",
  } satisfies T,
  heading: { ja: "公開範囲と同意", en: "Sharing and consent" } satisfies T,
  intro: {
    ja: "あなたの情報が、誰に・何のために・いつまで見えるかを、ここで確かめられます。同意は、あなたが押すまで「未同意」です。",
    en: "Check here who can see your information, for what, and until when. Consent stays “not given” until you press the button.",
  } satisfies T,
  back: {
    ja: "プロフィール設定へ戻る",
    en: "Back to profile settings",
  } satisfies T,
  toPrivacy: {
    ja: "公開範囲と同意の一覧を見る",
    en: "See what is shared and with whom",
  } satisfies T,
  whoLabel: { ja: "誰に見えるか", en: "Who can see it" } satisfies T,
  whyLabel: { ja: "何のために", en: "What for" } satisfies T,
  untilLabel: { ja: "いつまで", en: "Until when" } satisfies T,
  stateLabel: { ja: "いまの状態", en: "Current state" } satisfies T,
  loading: { ja: "読み込み中…", en: "Loading…" } satisfies T,
  loadFailed: {
    ja: "読み込めませんでした。",
    en: "Could not load this.",
  } satisfies T,
  retry: { ja: "再試行", en: "Retry" } satisfies T,
  skillsTitle: {
    ja: "公開しているスキル",
    en: "Skills you made public",
  } satisfies T,
  skillsWho: {
    ja: "ほかのメンバー（人・知識を探す、スカウトの検索結果）",
    en: "Other members (people search and Scout results)",
  } satisfies T,
  skillsWhy: {
    ja: "人を探す人が、あなたを見つけられるように",
    en: "So that people looking for skills can find you",
  } satisfies T,
  skillsUntil: {
    ja: "あなたが非公開に戻すまで。登録したスキルは、最初は非公開です。",
    en: "Until you make them private again. Skills start out private.",
  } satisfies T,
  skillsNone: {
    ja: "スキルを登録していません。",
    en: "You have not added any skills.",
  } satisfies T,
  skillsCount: {
    ja: "公開 {n} 件・非公開 {m} 件",
    en: "{n} public, {m} private",
  } satisfies T,
  skillsChange: {
    ja: "スキルの公開を変える",
    en: "Change which skills are public",
  } satisfies T,
  viewsTitle: {
    ja: "プロフィールの閲覧を、お互いに見えるようにする",
    en: "Let profile views be visible between people who both agree",
  } satisfies T,
  viewsWho: {
    ja: "同じく同意している人どうしだけ。あなたを見た人は、あなたにだけ表示されます。",
    en: "Only between people who have both agreed. Who viewed you is shown to you alone.",
  } satisfies T,
  viewsWhy: {
    ja: "誰が見たかを、お互いに知るため。評価や配置には使いません。",
    en: "So that people know who looked, in both directions. Never used for evaluation or placement.",
  } satisfies T,
  viewsUntil: {
    ja: "あなたが同意を取り消すまで。",
    en: "Until you withdraw your consent.",
  } satisfies T,
  viewsOn: { ja: "同意済み", en: "Agreed" } satisfies T,
  viewsOff: {
    ja: "未同意（閲覧は、どちら向きにも記録されません）",
    en: "Not agreed (no views are recorded in either direction)",
  } satisfies T,
  viewsAgree: { ja: "同意する", en: "Agree" } satisfies T,
  viewsWithdraw: { ja: "同意を取り消す", en: "Withdraw consent" } satisfies T,
  viewsConfirm: {
    ja: "取り消すと、これまでの閲覧の記録は、あなたが見たものも、見られたものも、すべて消えます。",
    en: "Withdrawing erases every recorded view, both the ones you made and the ones you received.",
  } satisfies T,
  viewsConfirmYes: { ja: "取り消す", en: "Withdraw" } satisfies T,
  viewsConfirmNo: { ja: "やめる", en: "Cancel" } satisfies T,
  viewsFailed: {
    ja: "変更できませんでした。",
    en: "Could not change it.",
  } satisfies T,
  tciTitle: {
    ja: "チーム文脈での反応と、最初の 30 日の計画",
    en: "Your reactions and first-30-days plan in Team Context",
  } satisfies T,
  tciWho: {
    ja: "あなただけ。PL・管理者を含め、ほかの人には見えません。",
    en: "You alone. Nobody else can see it, including leads and administrators.",
  } satisfies T,
  tciWhy: {
    ja: "あなた自身の確認と、あなたの一覧の調整のため。評価や配置には使いません。",
    en: "For your own checking and to adjust your own list. Never used for evaluation or placement.",
  } satisfies T,
  tciUntil: {
    ja: "反応は、最後の更新から 90 日（仮置き）で消えます。30 日の計画は、あなたが消すまで残ります（期限は未決）。どちらも、画面からいつでも消せます。",
    en: "Reactions are erased 90 days after the last update (provisional). The 30-day plan stays until you erase it (no limit decided yet). You can erase either from the screen at any time.",
  } satisfies T,
  tciState: {
    ja: "あなたが押した・書いた分だけ保存されます。",
    en: "Only what you pressed or wrote is stored.",
  } satisfies T,
  tciOpen: { ja: "チーム・案件を開く", en: "Open Team Context" } satisfies T,
  absentTitle: { ja: "ここに無いもの", en: "What is not here" } satisfies T,
  absent: [
    {
      ja: "Teams・SharePoint・通知など、ほかのシステムとの連携は、していません（合成データのみ）。",
      en: "No connection to Teams, SharePoint, notifications or other systems (synthetic data only).",
    },
    {
      ja: "同意を取り消した履歴は、まだ記録していません。分かるのは、いまの状態だけです。",
      en: "A history of withdrawn consent is not kept yet. Only the current state is known.",
    },
    {
      ja: "チーム設計への希望の共有は、本人向けの画面が、まだありません。",
      en: "Sharing your preferences for team design has no screen for you yet.",
    },
  ] satisfies T[],
};
