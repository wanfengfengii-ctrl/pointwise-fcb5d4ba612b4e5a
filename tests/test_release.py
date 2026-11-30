import re
from contextlib import closing
import sqlite3

from tests.support import GalleryTest, revise_programme, save_programme, sign_programme


class ReleaseTests(GalleryTest):
    def test_t3_catalog_switch_and_unchanged_archive(self):
        _, draft = save_programme(self.site, self.sample)
        _, _, first = sign_programme(self.site, draft)
        first_url = f"/desk/archive?release_id={first['release_id']}"
        archive_before = self.site.request(first_url).body
        self.assertEqual(self.site.get_json(self.api + '/current'), first)
        next_draft = revise_programme(self.site, self.sample, draft)
        _, _, second = sign_programme(self.site, next_draft)
        self.assertNotEqual(second['release_id'], first['release_id'])
        self.assertEqual(self.site.get_json(self.api + '/current'), second)
        self.assertEqual(self.site.get_json(f"/api/releases/{second['release_id']}"), second)
        self.assertEqual(self.site.get_json(f"/api/releases/{first['release_id']}"), first)
        self.assertEqual(self.site.request(first_url).body, archive_before)
        self.assertEqual([item['section_id'] for item in first['sections']], ['s2', 's1', 's3'])
        self.assertEqual([item['section_id'] for item in second['sections']], ['s1', 's2', 's3'])
        self.assertEqual(second['sections'][0]['body'], '我 到了新码头')
        self.assertNotEqual(first['sections'][1]['citations'], second['sections'][0]['citations'])
        entry = self.site.request(f'/exhibits/{self.exhibit}')
        self.assertEqual(entry.form('start').fields['release_id'], str(second['release_id']))

    def test_t3_lookup_404(self):
        self.site.get_json(self.api + '/current', status=404)
        self.site.get_json('/api/releases/999', status=404)
        self.site.request(f'/exhibits/{self.exhibit}', status=404)
        self.site.request('/desk/archive?release_id=999', status=404)
        self.site.request('/desk/archive?release_id=unknown', status=404)

    def test_t4_stale_approval_then_approve_current_form(self):
        _, draft = save_programme(self.site, self.sample)
        old_proof = self.site.post_json(self.api + '/proofs', {'version': draft['version']})
        old_url = f"/desk/proofs/{old_proof['proof_id']}"
        old_form = self.site.request(old_url).form('approve')
        old_compose = self.site.request(self.desk + '/draft').form('compose')
        next_draft = revise_programme(self.site, self.sample, draft)
        self.site.submit(old_compose, status=409)
        self.site.submit(old_form, status=409)
        self.assertEqual(self.site.get_json(f"/api/proofs/{old_proof['proof_id']}/approvals"), [])
        self.assertEqual(self.site.get_json(f"/api/proofs/{old_proof['proof_id']}"), old_proof)
        new_form = self.site.request(self.desk + '/draft').form('compose')
        self.assertEqual(new_form.fields['version'], str(next_draft['version']))
        new_proof_page = self.site.submit(new_form)
        new_approve = new_proof_page.form('approve')
        self.assertNotEqual(old_form.action, new_approve.action)
        self.assertIn('我 到了新码头', new_proof_page.body)
        approved_page = self.site.submit(new_approve)
        proof_id = int(new_approve.action.split('/')[-2])
        record, = self.site.get_json(f'/api/proofs/{proof_id}/approvals')
        self.assertEqual(record['proof_id'], proof_id)
        self.assertEqual(self.site.get_json(f"/api/approvals/{record['approval_id']}"), record)
        sign_href = re.search(r'href="([^"]+/sign\?approval_id=\d+)"', approved_page.body)[1]
        signed_page = self.site.submit(self.site.request(sign_href).form('sign'))
        published = self.site.get_json(self.api + '/current')
        self.assertEqual(published['proof_id'], proof_id)
        self.assertIn(f"发行原件 #{published['release_id']}", signed_page.body)

    def test_t5_current_proof_unapproved_keeps_entry(self):
        self.site.post_json(self.api + '/releases', {}, status=409)
        self.site.get_json(self.api + '/current', status=404)
        _, draft = save_programme(self.site, self.sample)
        _, first_approval, first_release = sign_programme(self.site, draft)
        changed = revise_programme(self.site, self.sample, draft)
        new_proof = self.site.post_json(self.api + '/proofs', {'version': changed['version']})
        self.site.post_json(self.api + '/releases', {'approval_id': first_approval['approval_id']}, status=409)
        self.site.post_json('/api/exhibits/other/releases', {'approval_id': first_approval['approval_id']}, status=409)
        self.assertEqual(self.site.get_json(self.api + '/current'), first_release)
        self.assertEqual(self.site.get_json(f"/api/proofs/{new_proof['proof_id']}/approvals"), [])
        with closing(sqlite3.connect(self.site.path)) as db:
            self.assertEqual(db.execute('SELECT release_id FROM releases').fetchall(), [(first_release['release_id'],)])
        new_approval = self.site.post_json(f"/api/proofs/{new_proof['proof_id']}/approve", {})
        published = self.site.post_json(self.api + '/releases', {'approval_id': new_approval['approval_id']})
        self.assertEqual(published['proof_id'], new_proof['proof_id'])
        self.assertEqual(self.site.get_json(self.api + '/current'), published)
