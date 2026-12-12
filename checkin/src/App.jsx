import React, { useState, useEffect } from 'react';
import { ThemeProvider } from './context/ThemeContext';
import AppNavigation from './components/AppNavigation';
import OpenHouseSignIn from './components/OpenHouseSignIn';
import ManagerChat from './components/ManagerChat';
import OfficeFloor from './components/OfficeFloor';
import SocialStudio from './components/SocialStudio';
import TasksDashboard from './components/TasksDashboard';

export default function App() {
  const [taskBadgeCount, setTaskBadgeCount] = useState(0);
  const [activeTab, setActiveTab] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    const tabParam = params.get('tab');
    if (tabParam === 'manager' || tabParam === 'crm' || tabParam === 'chat') return 'manager';
    if (tabParam === 'office' || tabParam === 'floor') return 'office';
    if (tabParam === 'social' || tabParam === 'studio') return 'social';
    if (tabParam === 'tasks' || tabParam === 'actions') return 'tasks';
    const saved = localStorage.getItem('checkin_active_tab');
    if (saved === 'crm') return 'manager';
    return saved || 'checkin';
  });

  useEffect(() => {
    localStorage.setItem('checkin_active_tab', activeTab);
  }, [activeTab]);

  useEffect(() => {
    const loadTaskCount = async () => {
      try {
        const res = await fetch('/api/manager/tasks?status=active&limit=50');
        const data = await res.json();
        if (data.ok && data.counts) {
          setTaskBadgeCount((data.counts.high_priority || 0) || (data.counts.active || 0));
        }
      } catch {
        // ignore background badge fetch errors
      }
    };
    loadTaskCount();
    const t = setInterval(loadTaskCount, 60000);
    return () => clearInterval(t);
  }, []);

  return (
    <ThemeProvider>
      <div className="min-h-[100dvh] bg-ivory dark:bg-charcoal text-neutral-900 dark:text-neutral-100 flex flex-col font-sans transition-colors duration-300">
        <AppNavigation 
          activeTab={activeTab} 
          setActiveTab={setActiveTab}
          taskBadgeCount={taskBadgeCount}
        />
        
        <main className="flex-1 flex flex-col">
          {activeTab === 'checkin' && (
            <OpenHouseSignIn onOpenCrm={() => setActiveTab('manager')} />
          )}
          {activeTab === 'manager' && (
            <ManagerChat onBackToCheckIn={() => setActiveTab('checkin')} />
          )}
          {activeTab === 'office' && (
            <OfficeFloor onOpenChat={() => setActiveTab('manager')} />
          )}
          {activeTab === 'social' && (
            <SocialStudio />
          )}
          {activeTab === 'tasks' && (
            <TasksDashboard onCountsChange={(c) => setTaskBadgeCount((c.high_priority || 0) || (c.active || 0))} />
          )}
        </main>
      </div>
    </ThemeProvider>
  );
}
