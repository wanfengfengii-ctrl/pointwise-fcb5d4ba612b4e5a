from tests.support import GalleryTest, operation_path, revise_programme, save_programme, sign_programme


class StartupTests(GalleryTest):
    def test_t6_restart_preserves_work_without_importing_sample(self):
        self.site.get_json('/api/interviews/H01/1', status=404)
        self.assertEqual(self.site.get_json(self.api + '/draft')['version'], 0)
        self.site.get_json(self.api + '/current', status=404)
        interview, draft = save_programme(self.site, self.sample)
        proof, approval, archive = sign_programme(self.site, draft)
        visit = self.site.post_json('/api/reading', {'release_id': archive['release_id']})
        address = f"/api/reading/{visit['session_id']}"
        payload = {'release_id': archive['release_id'], 'section_id': 's2', 'operation_id': 'shift-reading-1'}
        receipt = self.site.post_json(address + '/confirm', payload, status=200)
        edited = revise_programme(self.site, self.sample, draft)
        later_proof, later_approval, current = sign_programme(self.site, edited)
        for _ in range(2):
            self.site.restart()
            self.assertEqual(self.site.get_json(f"/api/interviews/H01/{interview['revision']}"), interview)
            self.assertEqual(self.site.get_json('/api/interviews/H01/2')['segments'][1]['body'], '等 新船𠮷')
            self.assertEqual(self.site.get_json(self.api + '/draft'), edited)
            self.assertEqual(self.site.get_json(self.api + f"/draft/{draft['version']}"), draft)
            self.assertEqual(self.site.get_json(f"/api/proofs/{proof['proof_id']}"), proof)
            self.assertEqual(self.site.get_json(f"/api/proofs/{later_proof['proof_id']}"), later_proof)
            self.assertEqual(self.site.get_json(f"/api/approvals/{approval['approval_id']}"), approval)
            self.assertEqual(self.site.get_json(f"/api/approvals/{later_approval['approval_id']}"), later_approval)
            self.assertEqual(self.site.get_json(f"/api/releases/{archive['release_id']}"), archive)
            self.assertEqual(self.site.get_json(self.api + '/current'), current)
            original = self.site.get_json(address)
            self.assertEqual(original['release_id'], archive['release_id'])
            self.assertEqual(original['confirmed'], [receipt])
            self.assertEqual(original['next_section']['body'], '我 到了')
            self.assertEqual(self.site.post_json(address + '/confirm', payload, status=200), receipt)
            self.assertEqual(self.site.get_json(operation_path(payload['operation_id'])), receipt)
