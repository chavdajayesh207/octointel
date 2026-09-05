"""
Octo Intelligence Engine - Manager
Orchestrates the real-time ingest-process-store loop using APScheduler.
Also schedules the email digest dispatcher for Pro/Max subscribers.
"""

from apscheduler.schedulers.background import BackgroundScheduler
import time
import os

from engine.storage_manager import storage
from engine.processor import processor
from engine.scrapers.news_rss import fetch_global_news
from engine.scrapers.finance_scout import fetch_market_intelligence
from engine.scrapers.crypto_scout import fetch_crypto_intelligence

class IntelligenceManager:
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.is_running = False

    def run_pipeline(self):
        """The main intelligence loop."""
        print(f"\n[O.I.E.] Starting Intelligence Pipeline Loop: {time.strftime('%H:%M:%S')}")
        
        # 1. Scrape from all sources
        raw_pool = []
        raw_pool.extend(fetch_global_news())
        raw_pool.extend(fetch_market_intelligence())
        raw_pool.extend(fetch_crypto_intelligence())
        
        print(f"[O.I.E.] Scraped {len(raw_pool)} raw items.")
        
        # 2. Filter & Process
        new_items_count = 0
        for item in raw_pool:
            if new_items_count >= 5:
                print("[O.I.E.] Reached maximum new items limit (5) for this cycle. Skipping remaining raw items to conserve CPU.")
                break
                
            title = item.get('title')
            url = item.get('url')
            
            # Use SHA-256 Dedup Check in MongoDB Atlas
            if storage.is_duplicate(title, url):
                continue

            # Save raw data to MongoDB
            storage.save_raw(item)
            
            # Process via AI (Ollama)
            processed_item = processor.process_item(item)
            
            # Save processed item to SQLite + Save Hash to Mongo Dedup
            if processed_item:
                storage.save_processed(processed_item)
                new_items_count += 1
                
        # 3. Cleanup old raw data (1-day retention)
        storage.cleanup_old_raw_data(days=1)
                
        print(f"[O.I.E.] Pipeline complete. Added {new_items_count} brand new intelligence items.")

    def run_digest(self):
        """Run the email digest dispatcher for Pro/Max subscribers."""
        try:
            from engine.email_digest import send_planned_digests
            send_planned_digests()
        except Exception as e:
            print(f"[O.I.E.] Email digest error: {e}")

    def start(self):
        """Starts the background scheduler."""
        if not self.is_running:
            # Prevent double-run in Flask Debug mode
            if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not os.environ.get('FLASK_DEBUG'):
                # ── Intelligence pipeline: every 5 minutes ────────────────
                self.scheduler.add_job(
                    self.run_pipeline,
                    'interval',
                    seconds=300,
                    next_run_time=None,
                    id='intelligence_pipeline'
                )

                # ── Email digest: every 15 minutes ────────────────────────
                # (Internally, each user is only sent email per their plan interval)
                self.scheduler.add_job(
                    self.run_digest,
                    'interval',
                    minutes=15,
                    id='email_digest'
                )

                self.scheduler.start()
                
                # Run the first pipeline in a background thread to avoid blocking Flask startup
                import threading
                thread = threading.Thread(target=self.run_pipeline)
                thread.daemon = True
                thread.start()
                
                self.is_running = True
                print("[O.I.E.] Intelligence Engine Manager started (Background).")
                print("[O.I.E.] Email Digest Scheduler running (every 15 min).")

# Global instance
engine_manager = IntelligenceManager()
