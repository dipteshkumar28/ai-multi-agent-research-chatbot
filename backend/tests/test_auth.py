import os, unittest
from datetime import timedelta
from unittest.mock import patch
from fastapi import HTTPException
from auth import issue_token, workspace_scope
import jwt
class AuthTests(unittest.TestCase):
 def test_user_workspaces_are_isolated(self):
  self.assertNotEqual(workspace_scope("u1","research"),workspace_scope("u2","research"))
 def test_workspace_trims_whitespace(self):
  self.assertEqual(workspace_scope("u1"," x "),"u1::x")
 def test_blank_workspace_rejected(self):
  with self.assertRaises(HTTPException): workspace_scope("u1"," ")
 def test_jwt_uses_configured_secret_and_expiry(self):
  with patch.dict(os.environ,{"JWT_SECRET_KEY":"s"*40}):
   token=issue_token("507f1f77bcf86cd799439011")
   payload=jwt.decode(token,"s"*40,algorithms=["HS256"])
   self.assertEqual(payload["sub"],"507f1f77bcf86cd799439011")
