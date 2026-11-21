import { useEffect, useRef, useState } from 'react';
import { apiClient } from '../api/client';
import { Avatar, Banner, Button, Card } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import './ProfileSettings.css';

const settingsPath = '/api/profile/settings';
const maxAvatarBytes = 2 * 1024 ** 2;

export default function ProfileSettings() {
  const { updateProfile } = useAuth();
  const [settings, setSettings] = useState(null);
  const [name, setName] = useState('');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [removeAvatar, setRemoveAvatar] = useState(false);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const fileInput = useRef(null);

  useEffect(() => {
    document.title = 'CyberArena | Profile settings';
    const controller = new AbortController();
    apiClient.get(settingsPath, { signal: controller.signal }).then(data => {
      setSettings(data);
      setName(data.display_name ?? '');
    }).catch(error => {
      if (error.name !== 'AbortError') setFeedback({ tone: 'danger', message: error.message });
    });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setPreview({ file, url: reader.result });
    reader.readAsDataURL(file);
    return () => {
      if (reader.readyState === FileReader.LOADING) reader.abort();
    };
  }, [file]);

  function choosePicture(event) {
    const selected = event.currentTarget.files[0] ?? null;
    if (selected?.size > maxAvatarBytes) {
      event.currentTarget.value = '';
      setFile(null);
      setPreview(null);
      setFeedback({ tone: 'danger', message: 'The picture must be 2 MB or smaller.' });
      return;
    }
    setFile(selected);
    setPreview(null);
    if (selected) setRemoveAvatar(false);
    setFeedback(null);
  }

  function removePicture() {
    fileInput.current.value = '';
    setFile(null);
    setPreview(null);
    setRemoveAvatar(Boolean(settings.avatar_url));
    setFeedback(null);
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setFeedback(null);
    const form = new FormData();
    form.set('display_name', name.trim());
    if (file) form.set('avatar', file);
    if (removeAvatar) form.set('remove_avatar', '1');

    try {
      const saved = await apiClient.postForm(settingsPath, form);
      updateProfile(saved);
      setSettings(saved);
      setName(saved.display_name ?? '');
      setFile(null);
      setPreview(null);
      setRemoveAvatar(false);
      if (fileInput.current) fileInput.current.value = '';
      setFeedback({ tone: 'success', message: 'Profile settings saved.' });
    } catch (error) {
      setFeedback({ tone: 'danger', message: error.message });
    } finally {
      setSaving(false);
    }
  }

  const pictureUrl = file ? preview?.url : removeAvatar ? null : settings?.avatar_url;

  return (
    <main className="profile-settings-page">
      <h1>Profile settings</h1>
      {feedback && <Banner tone={feedback.tone}>{feedback.message}</Banner>}
      {!settings && !feedback && <p role="status">Loading profile settings…</p>}
      {settings && (
        <Card>
          <form onSubmit={save} aria-busy={saving}>
            <fieldset className="profile-settings-fields" disabled={saving}>
              <div className="profile-settings-field">
                <label htmlFor="profile-display-name">Display name</label>
                <input id="profile-display-name" type="text" autoComplete="nickname" maxLength={40}
                  aria-describedby="profile-display-name-help" value={name} onChange={event => setName(event.target.value)} />
                <small id="profile-display-name-help">
                  Use 2 to 40 characters. English letters, digits, spaces, periods, underscores and hyphens are allowed.
                  Names must be unique regardless of case. Leave blank to use {settings.default_display_name}.
                </small>
              </div>
              <div className="profile-settings-field">
                <label htmlFor="profile-picture">Profile picture</label>
                <Avatar name={name.trim() || settings.default_display_name} avatarUrl={pictureUrl}
                  aria-label="Profile picture preview" className="profile-settings-preview" />
                <input id="profile-picture" type="file" ref={fileInput} onChange={choosePicture}
                  accept=".png,.jpg,.jpeg,.webp" aria-describedby="profile-picture-help" />
                <small id="profile-picture-help">PNG, JPEG or WebP, up to 2 MB.</small>
                {(file || (settings.avatar_url && !removeAvatar)) && (
                  <Button variant="outline" onClick={removePicture}>Remove picture</Button>
                )}
                {removeAvatar && <small role="status">Your picture will be removed when you save.</small>}
              </div>
              <Button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save'}</Button>
            </fieldset>
          </form>
        </Card>
      )}
    </main>
  );
}
