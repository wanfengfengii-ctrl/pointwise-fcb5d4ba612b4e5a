from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from tests.support import GalleryTest, operation_path, revise_programme, save_programme, sign_programme


class ReadingTests(GalleryTest):
    def setUp(self):
        super().setUp()
        _, self.draft = save_programme(self.site, self.sample)
        _, _, self.release = sign_programme(self.site, self.draft)
        entry = self.site.request(f'/exhibits/{self.exhibit}')
        self.first = self.site.submit(entry.form('start'), status=200)
        self.path = self.first.path
        self.api_path = '/api' + self.path

    def test_t6_browser_completes_in_frozen_order(self):
        expected = [('s2', '等 船𠮷', ['乙']), ('s1', '我 到了', ['甲']), ('s3', '等 船𠮷\n我 到了', ['乙', '甲'])]
        confirmed = []
        for section_id, body, refs in expected:
            current = self.site.request(self.path)
            form = current.form('finish')
            self.assertIn(f'data-section="{section_id}"', current.body)
            self.assertIn(body, current.body)
            labels = [f'H01 / r1 / {ref}' for ref in refs]
            self.assertIn('<ol>' + ''.join(f'<li>{label}</li>' for label in labels) + '</ol>', current.body)
            self.assertEqual(form.fields['section_id'], section_id)
            self.assertEqual(form.fields['release_id'], str(self.release['release_id']))
            view = self.site.submit(form, status=200)
            self.assertIn('已受理读完确认', view.body)
            self.assertIn(f'href="{self.path}"', view.body)
            receipt = self.site.get_json(operation_path(form.fields['operation_id']))
            self.assertEqual(receipt['section_id'], section_id)
            self.assertIn(f"回执 #{receipt['receipt_id']}", view.body)
            confirmed.append(receipt)
        finished = self.site.request(self.path)
        self.assertIn('已确认 3 节。', finished.body)
        self.assertNotIn('id="finish"', finished.body)
        positions = [finished.body.index(f"{r['section_id']} · 回执 #{r['receipt_id']}") for r in confirmed]
        self.assertEqual(positions, sorted(positions))
        progress = self.site.get_json(self.api_path)
        self.assertIsNone(progress['next_section'])
        self.assertEqual(progress['confirmed'], confirmed)
        for receipt in confirmed:
            self.assertEqual(receipt['status'], 'accepted')
            self.site.request('/receipts?operation_id=' + receipt['operation_id'])

    def test_t6_open_without_confirmation(self):
        initial_fields = self.first.form('finish').fields
        self.site.request(self.path)
        self.site.get_json(operation_path(initial_fields['operation_id']), status=404)
        progress = self.site.get_json(self.api_path)
        self.assertEqual(progress['confirmed'], [])
        self.assertEqual(progress['next_section']['section_id'], 's2')
        self.assertEqual(progress['next_section']['body'], '等 船𠮷')

    def test_t6_pinned_session_after_catalog_switch(self):
        self.site.submit(self.first.form('finish'), status=200)
        updated = revise_programme(self.site, self.sample, self.draft)
        _, _, replacement = sign_programme(self.site, updated)
        original = self.site.request(self.path)
        self.assertIn('我 到了</pre>', original.body)
        self.assertIn('H01 / r1 / 甲', original.body)
        self.assertEqual(original.form('finish').fields['release_id'], str(self.release['release_id']))
        fresh = self.site.request(f'/exhibits/{self.exhibit}').form('start')
        new = self.site.submit(fresh, status=200)
        self.assertNotEqual(new.path, original.path)
        self.assertIn('我 到了新码头', new.body)
        self.assertIn('H01 / r2 / 甲', new.body)
        self.assertEqual(new.form('finish').fields['release_id'], str(replacement['release_id']))

    def test_t6_unknown_ids(self):
        self.site.post_json('/api/reading', {'release_id': 999}, status=404)
        self.site.request('/reading/999', status=404)
        self.site.get_json('/api/reading/999', status=404)

    def test_t7_rejects_skip_foreign_release_and_reconfirmation(self):
        original = self.first.form('finish')
        response = self.site.submit(original, {'section_id': 's3'}, status=409)
        self.assertIn(f'href="{self.path}"', response.body)
        self.site.get_json(operation_path(original.fields['operation_id']), status=404)
        still_first = self.site.get_json(self.api_path)
        self.assertEqual(still_first['confirmed'], [])
        self.assertEqual(still_first['next_section']['section_id'], 's2')
        _, _, foreign = sign_programme(self.site, self.draft)
        self.site.submit(original, {'release_id': foreign['release_id']}, status=409)
        self.site.get_json(operation_path(original.fields['operation_id']), status=404)
        self.site.submit(original, status=200)
        self.site.submit(original, {'operation_id': 'repeat-with-new-number'}, status=409)
        self.site.get_json(operation_path('repeat-with-new-number'), status=404)
        progress = self.site.get_json(self.api_path)
        self.assertEqual(len(progress['confirmed']), 1)
        self.assertEqual(progress['next_section']['section_id'], 's1')

    def test_t8_replay_after_reopen_and_completed_replay(self):
        original = self.first.form('finish')
        first_result = self.site.submit(original, status=200)
        actual = self.site.get_json(operation_path(original.fields['operation_id']))
        updated = revise_programme(self.site, self.sample, self.draft)
        _, _, foreign = sign_programme(self.site, updated)
        self.site.restart()
        self.assertEqual(self.site.submit(original, status=200).body, first_result.body)
        self.assertEqual(self.site.get_json(operation_path(original.fields['operation_id'])), actual)
        self.site.submit(original, {'release_id': foreign['release_id']}, status=409)
        self.site.submit(original, {'section_id': 's1'}, status=409)
        new_session = self.site.post_json('/api/reading', {'release_id': self.release['release_id']})
        self.site.post_json(f"/api/reading/{new_session['session_id']}/confirm", {
            **original.fields, 'release_id': self.release['release_id'],
        }, status=409)
        progress = self.site.get_json(self.api_path)
        self.assertEqual(progress['confirmed'], [actual])
        self.assertEqual(progress['next_section']['body'], '我 到了')
        for _ in range(2):
            form = self.site.request(self.path).form('finish')
            self.site.submit(form, status=200)
        self.assertEqual(self.site.submit(original, status=200).body, first_result.body)
        self.site.submit(original, {'operation_id': 'unused-after-completion'}, status=409)
        self.site.get_json(operation_path('unused-after-completion'), status=404)
        self.assertEqual(len(self.site.get_json(self.api_path)['confirmed']), 3)
        self.site.request('/receipts?operation_id=unknown', status=404)
        self.site.get_json(operation_path('unknown'), status=404)

    def test_only_one_concurrent_first_confirmation(self):
        form = self.first.form('finish')
        gate = Barrier(2)

        def confirm(operation):
            gate.wait(timeout=5)
            payload = {**form.fields, 'operation_id': operation, 'release_id': self.release['release_id']}
            try:
                reply = self.site.post_json(self.api_path + '/confirm', payload, status=200)
            except AssertionError as exc:
                if 'got 409:' not in str(exc):
                    raise
                return operation, None
            return operation, reply

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(confirm, ['window-a', 'window-b']))
        accepted, = [receipt for _, receipt in results if receipt is not None]
        rejected, = [operation for operation, receipt in results if receipt is None]
        self.site.get_json(operation_path(rejected), status=404)
        progress = self.site.get_json(self.api_path)
        self.assertEqual(progress['confirmed'], [accepted])
        self.assertEqual(progress['next_section']['section_id'], 's1')
