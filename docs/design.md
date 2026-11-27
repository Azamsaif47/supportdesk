# Interface decisions

SupportDesk is a daily working inbox for a small customer support team, not a marketing dashboard.

- Primary question: who needs a reply, and what happened before this conversation?
- Objects: workspaces, owners, agents, customers, tickets, customer messages, replies, internal notes, and state changes.
- Typical scope: a team of 2–10 agents and tens of active tickets. New workspaces start empty.
- Most frequent action: open a conversation and reply, leave a private note, or change its owner.
- The queue carries customer identity, subject, company, urgency, and update recency.
- Counts and reports are calculated from SQLite records; filters change the displayed queue count.
- Reports answer how much work remains, who owns it, and how many conversations arrived in the last seven UTC days.
- Customers answer who the team is helping and their conversation count.
- Settings answer where customers can reach the team and who can access the workspace.
- Northstar is an optional, explicitly labelled demo workspace. It is not a real customer.

Design-taste style: **Framed sheet**, seed **210213204**, no redraws. The subdued blue-grey frame, IBM Plex Sans, and a custom headset mark distinguish the product. The queue and conversation are its signature composition: ownership and visibility appear beside the message, not in decorative metric tiles. The desktop sidebar is 228px, and the queue is 350px. Mobile shows one pane at a time with an explicit back action. The self-hosted font is distributed under the included SIL Open Font License.

No stock photography, generated raster assets, or fabricated business metrics are used.

## Visual verification

The final inbox was inspected at 1440, 768, and 390 pixels: zero failures and warnings. The placeholder-data check is explicitly allowed because the clearly labelled demo uses reserved example.com addresses rather than real customer addresses. All six generated screenshots were reviewed. The desktop pairs the queue with its conversation; tablet folds navigation; phone opens on the queue. Select padding was corrected after the first screenshot review so selected text is not clipped. Inbox counts, tabs, and reports derive from the same ticket records.

Browser checks verified navigation to reports, posting a reply, resolving a ticket, and reopening it. The queue remains the largest navigational region and the selected conversation holds the primary action. The blue-grey frame and headset mark are visible without overpowering the records. Remaining limitations: long conversations scroll the page rather than using a separately pinned composer, and reports require manual refresh. Sample records live only in seed_demo.py and must not be mistaken for customer data.
