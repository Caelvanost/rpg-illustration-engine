"""Regression tests for v0.5 prompt reliability (mocked VLM)."""
import json
import unittest
from unittest.mock import patch
from test_staged import cfg, params
import test_staged
from RPG_Illustration_Nodes.prompts import RPGPromptValidator
from RPG_Illustration_Nodes.staged import (
    RPGCharacterProfile, RPGSplitSceneInputs, RPGPromptSynthesis,
    RPGPromptBuilderV4, RPGSketchAnalyzer, RPGIdentityAnalyzer, compact,
)


class ReliabilityTests(unittest.TestCase):
    def scene(self, facts='long black hair, blue eyes, round glasses', trigger='id_a'):
        p = params('a', True)
        p['trigger_a'] = trigger
        p['profile_a'] = RPGCharacterProfile().profile('automatic', identity=facts)[0]
        return RPGSplitSceneInputs().assemble(**p)

    def generate(self, config, system, prompt, keys, images=(), stage=''):
        result, report = test_staged.PipelineTests().fake_generate(config, system, prompt, keys, images, stage)
        if stage == 'Sketch':
            result.update(visibility_a='left arm partly hidden', contacts_a='hand on table',
                          uncertainty_a='right hand ownership unclear')
        elif stage.startswith('Identity'):
            result['essential_accessories'] = 'silver pendant'
        else:
            result.update(accessories_a='none visible', interaction='resting', composition='medium shot')
        return result, report

    def test_strict_and_roles(self):
        _, _, _, _, scene = self.scene()
        identities = json.dumps({'a': {'facts': scene['profiles']['a']['identity'], 'observed': {}}})
        with patch('RPG_Illustration_Nodes.staged.generate', side_effect=self.generate):
            raw, resolved, report, _ = RPGPromptSynthesis().synthesize(
                scene, identities, '{"uncertainty_a":"right hand ownership unclear"}', cfg(), 'strict', True)
            self.assertEqual(json.loads(raw)['character_a'], 'long black hair, blue eyes, round glasses, linen shirt')
            self.assertIn('strict canonical facts', report)
            self.assertIn('review only', report)
            valid, _ = RPGPromptValidator().validate(raw, resolved)
            positive = RPGPromptBuilderV4().build(valid, resolved, 'bad anatomy')[2]
            self.assertIn('woman on left', positive)
            self.assertNotIn('right hand ownership unclear', positive)
            self.assertNotIn('grey eyes', positive)
            raw, resolved, _, _ = RPGPromptSynthesis().synthesize(scene, identities, '{}', cfg())
            valid, _ = RPGPromptValidator().validate(raw, resolved)
            self.assertIn('grey eyes', json.loads(raw)['character_a'])
            self.assertNotIn('woman on left', RPGPromptBuilderV4().build(valid, resolved, '')[2])

    def test_strict_without_facts_falls_back(self):
        _, _, _, _, scene = self.scene('')
        with patch('RPG_Illustration_Nodes.staged.generate', side_effect=self.generate):
            raw, _, _, _ = RPGPromptSynthesis().synthesize(scene, '{"a":{}}', '{}', cfg(), 'strict')
        self.assertIn('grey eyes', json.loads(raw)['character_a'])

    def test_absence_and_exact_trigger(self):
        _, _, _, _, scene = self.scene(trigger='none')
        raw = json.dumps({'character_a': 'none, None visible, unknown., legs hidden beneath blanket'})
        valid, _ = RPGPromptValidator().validate(raw, scene)
        self.assertEqual(json.loads(valid)['character_a'], 'none, legs hidden beneath blanket')
        self.assertEqual(compact('none visible', 'legs hidden beneath blanket'), 'legs hidden beneath blanket')
        self.assertTrue(RPGPromptBuilderV4().build(valid, scene, '')[2].startswith('none, '))

    def test_sketch_evidence_and_accessory(self):
        visual, _, _, _, scene = self.scene()
        with patch('RPG_Illustration_Nodes.staged.generate', side_effect=self.generate):
            ids, report = RPGIdentityAnalyzer().analyze(visual, scene, cfg(), False, 0)
            self.assertEqual(json.loads(ids)['a']['observed']['essential_accessories'], '')
            self.assertIn('ignored observed accessory', report)
            self.assertIn('round glasses', json.loads(ids)['a']['facts'])
            sketch, report = RPGSketchAnalyzer().analyze(visual, scene, cfg())
            self.assertEqual(json.loads(sketch)['contacts_a'], 'hand on table')
            self.assertIn('right hand ownership unclear', report)


if __name__ == '__main__':
    unittest.main()
