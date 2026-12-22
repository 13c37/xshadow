# detection

xshadow reads what x's own web app already holds in memory for each post and profile. it makes no requests. the rules follow [shadowban scanner](https://github.com/Robot-Inventor/shadowban-scanner) (mit, robot-inventor); the code is new.

## what counts as a problem

| shown | rule |
|---|---|
| account flagged as sensitive (possible shadowban) | `user.possibly_sensitive` |
| profile marked as sensitive media / offensive | `profile_interstitial_type` is `sensitive_media` / `offensive_profile_content` |
| profile behind a warning by x (type) | `profile_interstitial_type` is any other non-empty value; [twi-ext](https://github.com/Robot-Inventor/twi-ext) also lists `fake_account` and `timeout` |
| account withheld in de, tr | `withheld_in_countries` is not empty |
| new or limited account | `has_graduated_access === false` (a missing value counts as fine, like the original) |
| post marked as sensitive | `tweet.possibly_sensitive` |
| post age restricted | `possibly_sensitive && possibly_sensitive_editable === false`, or a blurred image interstitial (old client only) |
| reply ranked low by x (probable spam) | the reply's `conversation_section` is `LowQuality` |
| reply ranked low by x (possibly offensive) | the reply's `conversation_section` is `AbusiveQuality` |

no data, or data of an unexpected shape, shows nothing. the original warns that the account-level flags can have false positives and false negatives; they are a hint.

## old client (`#react-root`, `data-testid`)

react keeps props on dom nodes as `__reactProps$…`. for a post (`article[data-testid=tweet]`) the tweet sits in the props of the action bar `div[role=group][id]`: `children[1].props.retweetWithCommentLink.state.quotedStatus`. if x moves it, the script searches the props of the bar, its ancestors and the article's wrappers (bounded depth) for an object with a `user` that has the account fields. the profile reads the fiber of `[data-testid=UserName]` (`children[0].props.children[1].props.user`) and only trusts it when its `screen_name` matches the url.

## new client (x-web: entry script `x-web/entry-client*.js`, no `#react-root`)

posts are relay fragment refs, not data. from an `article` the script takes its `__reactFiber$…` and walks `.return`:

1. a fiber's props hold `tweet: { __id }`. the fragment whose record has the `rest_id` of the article's own status link wins (reposts carry an outer fragment).
2. a fiber's context list (`dependencies.firstContext`, linked by `.next`) holds a value with `environment.getStore` (or `getStore` itself): the relay environment.
3. `environment.getStore().getSource().get(id)` is the record. links are `{ __ref: id }`: tweet `core` → `user_results` → `result` (user). field names can carry arguments (`name(args)`), which are matched by prefix.

fields found on the real client (checked on x.com, 13 dec 2026): `User.possibly_sensitive`, `User.has_graduated_access`, `UserProfileMetadata.profile_interstitial_type`, `ApiUser.withheld_in_countries`, `LegacyTweet.possibly_sensitive`. profile: a `user` prop with `__id` on the way up from `main h1`; if there is none, the store is searched for the user with the url's screen name.

### post authors have no account fields on timelines

checked on x.com (22 dec 2026, logged in, home timeline: 123 posts by 61 authors). every author's `User` record lacked `possibly_sensitive`, `has_graduated_access`, `withheld_in_countries` and `profile_interstitial_type`, and none of them came later. the post's own `LegacyTweet.possibly_sensitive` is there. a profile page loads the account fields into the profile's own `User` record. so for posts:

- a flag shows as soon as it is seen, also with a partial author record (usually "post marked as sensitive").
- "no problems found" needs the account fields (`User.possibly_sensitive` is present). until then the post shows nothing and is read again: 20 times every 400 ms, then every 3 s.
- a post that already shows a flag is not read again, so account flags that arrive after it are added when x draws the post anew.
- if none of the fragments has the `rest_id` of the article's link, there is no data. another post's record is never used in its place (none of the 123 posts needed it).

### replies x ranks low

on a post's page x sorts every reply into a section and sends it along with the reply. the idea is from shadowban scanner's open issue [783](https://github.com/Robot-Inventor/shadowban-scanner/issues/783).

| client | path |
|---|---|
| new | the nearest fiber above the `article` with `item: { __id }`: `TimelineTimelineItem` → `client_event_info` → `details` → `conversation_details` → `conversation_section` |
| old | props of the article's parent: `children.props.entry.itemMetadata.clientEventInfo.details.conversationDetails.conversationSection` |

checked on x.com (22 dec 2026, new client, logged in, one busy thread): all 121 sections loaded with the page were `HighQuality`; after a click on x's own **show probable spam** button 72 `LowQuality` ones came, and all 18 replies drawn there had it. the post itself has no section.

- it describes one reply under one post as sent to this viewer. it says nothing about the account, so the text never calls it a shadowban.
- `AbusiveQuality` was not seen live; the value comes from issue 783.
- the old client's path was not checked live.
- open: whether x sends authors `LowQuality` for their own reply.

## what only x's own report shows

labels such as `SPAM_HIGH_RECALL` or `DO_NOT_AMPLIFY` are not in the page's data. x lists them per month at `https://x.com/i/under_the_hood`, for the logged-in account only ([x's label list](https://github.com/xai-org/x-algorithm/blob/main/under-the-hood/strato/lib/underTheHoodLabels.strato)). opened on x.com on 22 dec 2026: it forwards to `/i/jf/under_the_hood` and asks for 10 or more posts in the prior month and an account at least 1 year old. xshadow links it and never loads or reads it.

## who is "you"

the settings tell your own posts and profile from other people's, so the script needs the logged-in account's screen name (compared case-insensitively with a post's author or the profile name). it looks until found, then keeps it; unknown means every place counts as someone else's.

1. the profile link: old client `a[data-testid="AppTabBar_Profile_Link"]`; new client a link in `nav` / `header` with an `aria-label` containing "profil" and a single-segment href.
2. new client only, when there is no such link: the relay store's record with `__typename` `Viewer`, followed through its links (`user_results` → `result`) to the `User`.

## verified and not

- verified on real x (dec 2026): the new client's fiber and store path and the field list above, read in a logged-in session. which account fields post authors have: see above.
- verified on real x (22 dec 2026, new client): a clean profile has `possibly_sensitive: false`, `profile_interstitial_type: ""` and `withheld_in_countries: null`. the logged-in user is found both ways: one nav link with an `aria-label` containing "profil", and `Viewer` → `user_results` → `result`, both naming the same account.
- the one profile checked that day had no `has_graduated_access`; only the logged-in user's record had it. so "new or limited account" may only ever show for your own account on the new client.
- not available on the new client: `possibly_sensitive_editable` and the media visibility data, so "post age restricted" can only show on the old client. the media-level flags the store has (`sensitive_media_warning`) are not used: the original does not use them and their meaning is unverified.
- verified on real x (22 dec 2026, new client): the action bar, which the notice sits right above, is a `[role=group]` only once the post has a reply, repost or like, otherwise a plain `div`. its buttons carry `data-engagement-action` either way.
- not verified on the real page: where the notice sits on profiles on the new client (right under the @handle, or under the `/<name>/following` row if x draws no handle); the tests only check the simulated pages.
- the old client was not checked live, its paths come from the original and from twi-ext, which reads the same props.
