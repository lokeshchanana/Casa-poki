import React, { useState, useEffect } from 'react';
import { ThemeProvider } from './context/ThemeContext';
import AppNavigation from './components/AppNavigation';
import OpenHouseSignIn from './components/OpenHouseSignIn';
import AgentView from './components/AgentView';
import SocialStudio from './components/SocialStudio';

export default function App() {
  const [agentBadgeCount, setAgentBadgeCount] = useState(0);
  const [activeTab, setActiveTab] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    const tabParam = params.get('tab');
    if (
      tabParam === 'agentview' ||
      tabParam === 'manager' ||
      tabParam === 'crm' ||
      tabParam === 'chat' ||
      tabParam === 'office' ||
      tabParam === 'floor' ||
      tabParam === 'tasks' ||
      tabParam === 'actions'
    ) {
      return 'agentview';
    }
    if (tabParam === 'social' || tabParam === 'studio') return 'social';
    if (tabParam === 'checkin') return 'checkin';
    const saved = localStorage.getItem('checkin_active_tab');
    if (['crm', 'manager', 'office', 'tasks'].includes(saved)) return 'agentview';
    return saved || 'checkin';
  });

  useEffect(() => {
    localStorage.setItem('checkin_active_tab', activeTab);
  }, [activeTab]);

  useEffect(() => {
    const loadBadge = async () => {
      try {
        const [taskRes, socialRes, monRes] = await Promise.allSettled([
          fetch('/api/manager/tasks?status=active&limit=50').then((r) => r.json()),
          fetch('/api/manager/social/posts?status=PENDING_APPROVAL&limit=25').then((r) => r.json()),
          fetch('/api/manager/office/monitors').then((r) => r.json()),
        ]);
        const tCount = taskRes.status === 'fulfilled' && taskRes.value?.ok ? (taskRes.value.counts?.active || 0) : 0;
        const sCount = socialRes.status === 'fulfilled' && socialRes.value?.ok ? (socialRes.value.posts?.length || 0) : 0;
        const mCount = monRes.status === 'fulfilled' && monRes.value?.ok
          ? (monRes.value.monitors || []).filter((m) => String(m.status || '').toUpperCase() !== 'UP').length
          : 0;
        setAgentBadgeCount(tCount + sCount + mCount);
      } catch {
        // ignore background badge fetch errors
      }
    };
    loadBadge();
    const t = setInterval(loadBadge, 60000);
    return () => clearInterval(t);
  }, []);

  return (
    <ThemeProvider>
      <div className="min-h-[100dvh] bg-ivory dark:bg-charcoal text-neutral-900 dark:text-neutral-100 flex flex-col font-sans transition-colors duration-300">
        <AppNavigation 
          activeTab={activeTab} 
          setActiveTab={setActiveTab}
          agentBadgeCount={agentBadgeCount}
        />
        
        <main className="flex-1 flex flex-col">
          {activeTab === 'checkin' && (
            <OpenHouseSignIn onOpenCrm={() => setActiveTab('agentview')} />
          )}
          {activeTab === 'agentview' && (
            <AgentView
              onCountsChange={(n) => setAgentBadgeCount(n)}
              onOpenSocial={() => setActiveTab('social')}
            />
          )}
          {activeTab === 'social' && (
            <SocialStudio />
          )}
        </main>
      </div>
    </ThemeProvider>
  );
}
