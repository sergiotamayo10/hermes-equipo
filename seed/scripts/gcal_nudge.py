"""Calendar reminders for the "Avisos de calendario" cron job. The logic ships in the image
(/app/google_tools/gcal_nudge.py) so it is updated on every redeploy; this file only starts it."""
import runpy

runpy.run_path("/app/google_tools/gcal_nudge.py", run_name="__main__")
