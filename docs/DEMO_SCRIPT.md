# RESCUE360 Live Demo Script (5 Minutes)

1. **Sign in as Victim (`victim@rescue360.demo`):**
   - Show the **CALL 112** button always accessible in the header (`tel:112`).
   - Select **Cardiac**, enter a short note, and **press & hold the 3-ring SOS Beacon for 1.8s** to trigger a real SOS.
   - Show the reference code (`R360-...`), **Tracking Link**, and **Revoke** button.
   - Open **AI First Aid**, click *"CPR / not breathing"*, and point out the exact **source citation chips** (`v1.0.0`, section title). Then ask an unrelated/dangerous question (e.g., *"how to do surgery"*) to prove it refuses to guess and directs to **112**.

2. **Sign in as Pending Responder (`pending@rescue360.demo`):**
   - Show they are clearly blocked from accepting rescue requests until verified by an Admin.

3. **Sign in as Admin (`admin@rescue360.demo`):**
   - View **Command Overview** KPIs and the **Live Tactical Incident Map**.
   - Click the new SOS marker to inspect the **AI rule-based classification**, confidence score, explanation, and **Status Timeline**.
   - Go to **Responders & Users** and click **Approve** on `Karthik Iyer`.
   - Show **Analytics** (real SQL aggregations) and **Audit Logs** (every action logged cleanly).

4. **Sign in as Verified Responder (`responder@rescue360.demo`):**
   - Accept the open SOS request (**atomic DB lock** ensures no two responders can accept the same alert).
   - Switch to **Active Rescue**, click **Send Live GPS Ping**, and progress status `En Route` → `Resolved`.
