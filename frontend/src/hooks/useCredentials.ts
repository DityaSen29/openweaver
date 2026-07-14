import { useState, useEffect } from 'react';

export function useCredentials() {
  const [geminiKey, setGeminiKey] = useState<string>('');
  const [githubToken, setGithubToken] = useState<string>('');

  useEffect(() => {
    const savedGemini = localStorage.getItem('geminiKey') || '';
    const savedGithub = localStorage.getItem('githubToken') || '';
    setGeminiKey(savedGemini);
    setGithubToken(savedGithub);
  }, []);

  const saveCredentials = (gemini: string, github: string) => {
    localStorage.setItem('geminiKey', gemini);
    localStorage.setItem('githubToken', github);
    setGeminiKey(gemini);
    setGithubToken(github);
  };

  const clearCredentials = () => {
    localStorage.removeItem('geminiKey');
    localStorage.removeItem('githubToken');
    setGeminiKey('');
    setGithubToken('');
  };

  return {
    geminiKey,
    githubToken,
    saveCredentials,
    clearCredentials,
  };
}
