"""CPU spatial matching and lazy execution tests (detector mocked)."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import torch
from RPG_Illustration_Nodes.face_regions import RPGRegionalFaceDetector, associate, align_mask, face_model_choices, resolve_face_model, detect_boxes, DEFAULT_MODEL, NO_MODEL

class FaceRegionsTests(unittest.TestCase):
    def setUp(self):
        self.a = torch.zeros(12, 12)
        self.a[:, :6] = 1
        self.b = 1-self.a
        self.boxes = [{'box':[1,1,5,5], 'confidence':.9}, {'box':[7,1,11,5], 'confidence':.8}]
        self.opts = dict(enabled=True, model_name='example.onnx', confidence=.65,
                         min_overlap=.5, min_margin=.15, max_side=1024)
    def test_mask_matching_not_alphabetical(self):
        r=associate(self.boxes, {'a':self.b,'c':self.a}, ['a','c'])
        self.assertEqual([x['slot'] for x in r], ['c','a'])
    def test_ambiguity(self):
        r=associate(self.boxes, {'a':self.a,'b':self.a}, ['a','b'])
        self.assertTrue(all(x['slot'] is None for x in r))
    def test_duplicate_slot(self):
        r=associate(self.boxes, {'a':torch.ones(12,12),'b':torch.zeros(12,12)}, ['a','b'])
        self.assertTrue(all(x['reason']=='multiple_faces_for_slot' for x in r))
    def test_solo(self):
        self.assertEqual(associate(self.boxes[:1], {}, ['f'])[0]['slot'], 'f')
        self.assertTrue(all(x['slot'] is None for x in associate(self.boxes, {}, ['f'])))
    def test_resize_and_invalid(self):
        self.assertEqual(tuple(align_mask(self.a,24,24).shape),(24,24))
        with self.assertRaises(ValueError):
            align_mask(torch.zeros(12,12),12,12)
    def test_lazy(self):
        n=RPGRegionalFaceDetector()
        self.assertEqual(n.check_lazy_status(False, image=None,scene=None),[])
        self.assertEqual(n.check_lazy_status(True, image=None,scene=None),['scene'])
        self.assertEqual(n.check_lazy_status(True, image=None,scene={'active':['a','c']},
                         mask_a=None,mask_b=None,mask_c=None),['image','mask_a','mask_c'])
        self.assertEqual(n.check_lazy_status(True, image=None,scene={'active':[]}),[])
        with patch('RPG_Illustration_Nodes.face_regions.detect_boxes') as call:
            self.assertEqual(n.detect(**dict(self.opts,enabled=False))[1]['status'],'disabled')
            self.assertEqual(n.detect(**self.opts,scene={'active':[]})[1]['status'],'no_active_slots')
            call.assert_not_called()
    def test_preview_not_mutating_source(self):
        n=RPGRegionalFaceDetector()
        image=torch.zeros(1,12,12,3)
        with patch('RPG_Illustration_Nodes.face_regions.detect_boxes', return_value=self.boxes):
            preview,data,report=n.detect(**self.opts,image=image,scene={'active':['a','b']},
                                          mask_a=self.a,mask_b=self.b)
        self.assertEqual([r['slot'] for r in data['regions']],['a','b'])
        self.assertEqual(data['missing_slots'],[])
        self.assertTrue(torch.equal(image,torch.zeros_like(image)))
        self.assertEqual(preview.shape,image.shape)

    def test_model_dropdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'face_detection'
            with patch('RPG_Illustration_Nodes.face_regions.face_model_directories', return_value=[directory]):
                self.assertEqual(face_model_choices(), [NO_MODEL])
                self.assertEqual(RPGRegionalFaceDetector.INPUT_TYPES()['required']['model_name'][1]['default'], NO_MODEL)
                directory.mkdir()
                (directory / DEFAULT_MODEL).touch()
                (directory / 'other.ONNX').touch()
                (directory / 'notes.txt').touch()
                (directory / 'directory.onnx').mkdir()
                (directory / 'directory.onnx' / 'nested.onnx').touch()
                choices, options = RPGRegionalFaceDetector.INPUT_TYPES()['required']['model_name']
                self.assertEqual(choices, [NO_MODEL, DEFAULT_MODEL, 'other.ONNX'])
                self.assertEqual(options['default'], DEFAULT_MODEL)
                self.assertEqual(resolve_face_model(DEFAULT_MODEL), directory / DEFAULT_MODEL)
                external = Path(tmp) / 'external'
                external.mkdir()
                (external / DEFAULT_MODEL).touch()
                (external / 'external.onnx').touch()
                with patch('RPG_Illustration_Nodes.face_regions.face_model_directories', return_value=[external,directory]):
                    self.assertEqual(face_model_choices(), [NO_MODEL,'external.onnx',DEFAULT_MODEL,'other.ONNX'])
                    self.assertEqual(resolve_face_model(DEFAULT_MODEL), external / DEFAULT_MODEL)
                    self.assertEqual(resolve_face_model('other.ONNX'), directory / 'other.ONNX')
                    with self.assertRaises(ValueError):resolve_face_model('../external.onnx')

    def test_no_model_selection(self):
        with self.assertRaisesRegex(ValueError, 'select a local YuNet'):
            detect_boxes(None, NO_MODEL, .65, 1024)
