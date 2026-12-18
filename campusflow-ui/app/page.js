'use client';

import { useState, useEffect, useRef } from 'react';
import { 
  GraduationCap, 
  Lock, 
  Mail, 
  User, 
  ChevronDown, 
  Send, 
  Search, 
  Calendar, 
  Bell, 
  LogOut, 
  FileText, 
  CheckCircle, 
  Loader2, 
  ChevronRight,
  Info,
  Clock,
  Sparkles
} from 'lucide-react';

const API_URL = '/api';

// Timetable schedules
const STUDENT_CALENDARS = {
  'STU001': [
    { time: '08:00 - 09:50', title: 'Chemistry Lab', type: 'lab' },
    { time: '10:00 - 12:00', title: 'Free Slot', type: 'empty' },
    { time: '13:00 - 14:30', title: 'Advanced Database Lecture', type: 'class' },
    { time: '15:00 - 17:00', title: 'Free Slot', type: 'empty' }
  ],
  'STU002': [
    { time: '08:00 - 09:50', title: 'Free Slot', type: 'empty' },
    { time: '10:00 - 12:00', title: 'Free Slot', type: 'empty' },
    { time: '13:00 - 14:30', title: 'Free Slot', type: 'empty' },
    { time: '15:00 - 17:00', title: 'Free Slot', type: 'empty' }
  ]
};

export default function Page() {
  // App views: 'login' | 'register' | 'dashboard'
  const [view, setView] = useState('login');
  
  // Auth state
  const [currentUser, setCurrentUser] = useState(null);
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  
  // Register state
  const [regName, setRegName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regStudentId, setRegStudentId] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [regInviteCode, setRegInviteCode] = useState('');

  // UI state
  const [activeTab, setActiveTab] = useState('notices');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedItem, setSelectedItem] = useState(null); // Modal popup detail
  
  // Chat state
  const [chatMessages, setChatMessages] = useState([
    {
      sender: 'agent',
      text: `Hello! I am CampusFlow, your student assistant.\n\nHow can I help you today? You can ask me to:\n• Search noticeboards for announcements\n• Look up campus events and workshops\n• Check your class schedule for conflicts\n• Register you for upcoming events`
    }
  ]);
  const [inputMessage, setInputMessage] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [activeModel, setActiveModel] = useState('Ollama Local: Llama 3');
  const [registrations, setRegistrations] = useState([]);
  const [notices, setNotices] = useState([]);
  const [emails, setEmails] = useState([]);
  const [events, setEvents] = useState([]);
  const [calendarEntries, setCalendarEntries] = useState([]);
  const [chatSessionId, setChatSessionId] = useState(null);
  const [dashboardLoading, setDashboardLoading] = useState(false);
  const [expandedTraceIndex, setExpandedTraceIndex] = useState(null);

  const messagesEndRef = useRef(null);

  // Restore conversations from the authenticated student's server-side history.
  const loadChatHistory = async () => {
    try {
      const sessionsResponse = await fetch(API_URL + '/chat/sessions', { credentials: 'same-origin' });
      if (!sessionsResponse.ok) throw new Error('Unable to load conversations.');
      const sessionsData = await sessionsResponse.json();
      let activeSession = sessionsData.items && sessionsData.items[0];

      if (!activeSession) {
        const createResponse = await fetch(API_URL + '/chat/sessions', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({})
        });
        if (!createResponse.ok) throw new Error('Unable to create a conversation.');
        activeSession = await createResponse.json();
      }

      setChatSessionId(activeSession.id);
      const messagesResponse = await fetch(
        API_URL + '/chat/sessions/' + activeSession.id + '/messages',
        { credentials: 'same-origin' }
      );
      if (!messagesResponse.ok) throw new Error('Unable to load conversation messages.');
      const messagesData = await messagesResponse.json();
      const restored = (messagesData.items || []).map(message => ({
        sender: message.role === 'user' ? 'student' : 'agent',
        text: message.content,
        metadata: message.metadata || undefined
      }));
      setChatMessages(restored.length ? restored : [{
        sender: 'agent',
        text: 'Hello! I am CampusFlow, your student assistant.\\n\\nHow can I help you today? You can ask me to:\\n• Search noticeboards for announcements\\n• Look up campus events and workshops\\n• Check your class schedule for conflicts\\n• Register you for upcoming events'
      }]);
    } catch (error) {
      console.error('Failed to restore chat history', error);
    }
  };

  const loadDashboardData = async () => {
    setDashboardLoading(true);
    try {
      const endpoints = ['notices', 'emails', 'events', 'calendar'];
      const responses = await Promise.all(endpoints.map(endpoint =>
        fetch(API_URL + '/' + endpoint, { credentials: 'same-origin' })
      ));
      const payloads = await Promise.all(responses.map(async response => {
        if (!response.ok) throw new Error('Unable to load campus dashboard data.');
        return response.json();
      }));
      setNotices(payloads[0].items || []);
      setEmails(payloads[1].items || []);
      setEvents(payloads[2].items || []);
      setCalendarEntries(payloads[3].items || []);
    } catch (error) {
      console.error('Failed to load live dashboard data', error);
    } finally {
      setDashboardLoading(false);
    }
  };


  // Restore the UI profile only after the server validates its HttpOnly session cookie.
  useEffect(() => {
    const restoreSession = async () => {
      try {
        const response = await fetch(`${API_URL}/auth/me`, { credentials: 'same-origin' });
        if (!response.ok) throw new Error('Session is not valid');
        const data = await response.json();
        setCurrentUser(data.user);
        setView('dashboard');
        loadChatHistory();
        loadDashboardData();
      } catch {
        }
    };
    restoreSession();
    fetchActiveModel();
  }, []);

  // Fetch registrations whenever user switches to dashboard
  useEffect(() => {
    if (currentUser) {
      loadRegistrations();
      loadDashboardData();
      loadChatHistory();
    }
  }, [currentUser]);

  // Auto-scroll messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages, isTyping]);

  const fetchActiveModel = async () => {
    try {
      const response = await fetch(`${API_URL}/health`);
      const data = await response.json();
      if (data.model_name) {
        setActiveModel(`${data.llm_provider}: ${data.model_name}`);
      }
    } catch (err) {
      console.error('Failed to retrieve model information', err);
    }
  };

  const loadRegistrations = async () => {
    if (!currentUser) return;
    try {
      const response = await fetch(`${API_URL}/registrations/${currentUser.studentId}`, { credentials: 'same-origin' });
      const data = await response.json();
      if (!data.error) {
        setRegistrations(data);
      }
    } catch (err) {
      console.error('Failed to load registrations', err);
    }
  };

  // Sign In submit: credentials are verified by the Flask backend.
  const handleSignIn = async (e) => {
    e.preventDefault();
    if (!loginEmail || !loginPassword) {
      alert('Please enter your email and password.');
      return;
    }
    try {
      const response = await fetch(`${API_URL}/auth/login`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: loginEmail, password: loginPassword })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Sign in failed.');
      setCurrentUser(data.user);
      setView('dashboard');
      loadChatHistory();
    } catch (error) {
      alert(error.message || 'Unable to sign in.');
    }
  };

  // Sign Up submit: password hashing and uniqueness checks happen server-side.
  const handleSignUp = async (e) => {
    e.preventDefault();
    if (!regName || !regEmail || !regStudentId || !regPassword) {
      alert('Please fill out all signup fields.');
      return;
    }
    try {
      const response = await fetch(`${API_URL}/auth/register`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: regName,
          email: regEmail,
          student_id: regStudentId,
          password: regPassword,
          invite_code: regInviteCode
        })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Account creation failed.');
      localStorage.setItem('campusflow_session', JSON.stringify(data.user));
      setCurrentUser(data.user);
      setView('dashboard');
      loadChatHistory(data.user.studentId);
    } catch (error) {
      alert(error.message || 'Unable to create account.');
    }
  };

  const handleLogout = async () => {
    try {
      await fetch(`${API_URL}/auth/logout`, {
        method: 'POST',
        credentials: 'same-origin'
      });
    } catch (error) {
      console.error('Sign out request failed', error);
    } finally {
      localStorage.removeItem('campusflow_session');
      setCurrentUser(null);
      setView('login');
      setChatMessages([
        {
          sender: 'agent',
          text: `Hello! I am CampusFlow, your student assistant.\n\nHow can I help you today? You can ask me to:\n• Search noticeboards for announcements\n• Look up campus events and workshops\n• Check your class schedule for conflicts\n• Register you for upcoming events`
        }
      ]);
      setLoginEmail('');
      setLoginPassword('');
    }
  };

  const applySuggestion = (text) => {
    setInputMessage(text);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const sendMessage = async () => {
    const text = inputMessage.trim();
    if (!text || !currentUser) return;

    const updatedMessagesBefore = [...chatMessages, { sender: 'student', text }];
    setChatMessages(updatedMessagesBefore);
    localStorage.setItem(`campusflow_chat_${currentUser.studentId}`, JSON.stringify(updatedMessagesBefore));
    
    setInputMessage('');
    setIsTyping(true);

    try {
      // Map chat messages to history array for backend
      const historyPayload = updatedMessagesBefore.slice(0, -1).map(msg => ({
        role: msg.sender === 'student' ? 'user' : 'assistant',
        content: msg.text
      }));

      const response = await fetch(`${API_URL}/chat`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          history: historyPayload
        })
      });

      setIsTyping(false);
      const data = await response.json();

      if (data.error) {
        const updatedMessagesError = [...updatedMessagesBefore, {
          sender: 'agent',
          text: `Sorry, I encountered an error: ${data.error}`
        }];
        setChatMessages(updatedMessagesError);
        localStorage.setItem(`campusflow_chat_${currentUser.studentId}`, JSON.stringify(updatedMessagesError));
        return;
      }

      const updatedMessagesSuccess = [...updatedMessagesBefore, {
        sender: 'agent',
        text: data.response,
        metadata: data.metadata
      }];
      setChatMessages(updatedMessagesSuccess);
      localStorage.setItem(`campusflow_chat_${currentUser.studentId}`, JSON.stringify(updatedMessagesSuccess));

      // Reload registrations to sync calendar
      loadRegistrations();

    } catch (err) {
      setIsTyping(false);
      const updatedMessagesError = [...updatedMessagesBefore, {
        sender: 'agent',
        text: "I'm sorry, but I failed to communicate with the CampusFlow service. Please check if the server is running."
      }];
      setChatMessages(updatedMessagesError);
      localStorage.setItem(`campusflow_chat_${currentUser.studentId}`, JSON.stringify(updatedMessagesError));
    }
  };

  // Schedule representation
  const renderCalendarGrid = () => {
    const blocks = STUDENT_CALENDARS[currentUser?.studentId] || [
      { time: '08:00 - 09:50', title: 'Free Slot', type: 'empty' },
      { time: '10:00 - 12:00', title: 'Free Slot', type: 'empty' },
      { time: '13:00 - 14:30', title: 'Free Slot', type: 'empty' },
      { time: '15:00 - 17:00', title: 'Free Slot', type: 'empty' }
    ];

    return blocks.map((block, idx) => {
      let blockType = block.type;
      let blockTitle = block.title;

      // If registered for IoT Workshop (EVT042), show in 10:00 slot
      const isRegisteredForIoT = registrations.some(reg => reg.event_id === 'EVT042');
      if (isRegisteredForIoT && block.time === '10:00 - 12:00') {
        blockType = 'workshop-registered';
        blockTitle = '⭐ Registered: IoT Workshop';
      }

      let typeClasses = 'border-slate-800 text-slate-400 hover:bg-white/5 cursor-pointer';
      if (blockType === 'class') typeClasses = 'bg-sky-500/10 border-sky-500/30 text-sky-400 hover:bg-sky-500/15 cursor-pointer';
      if (blockType === 'lab') typeClasses = 'bg-violet-500/10 border-violet-500/30 text-violet-400 hover:bg-violet-500/15 cursor-pointer';
      if (blockType === 'workshop-registered') typeClasses = 'bg-emerald-500/10 border-emerald-500/40 text-emerald-400 hover:bg-emerald-500/15 cursor-pointer shadow-[0_0_10px_rgba(16,185,129,0.1)]';
      if (blockType === 'empty') typeClasses = 'border-dashed border-slate-800/80 text-slate-500 cursor-default';

      return (
        <div key={idx} className="grid grid-cols-[55px_1fr] gap-3 items-center min-h-[48px] py-1 border-b border-white/5 last:border-b-0">
          <span className="font-mono text-[10px] text-slate-500 text-right">{block.time.split(' - ')[0]}</span>
          <div 
            className={`rounded-lg border p-2 text-xs font-semibold transition-all ${typeClasses}`}
            onClick={() => {
              if (blockType !== 'empty') {
                setSelectedItem({
                  title: blockTitle,
                  content: `This is a scheduled ${blockType.toUpperCase()} block on your personal calendar spanning ${block.time}. Make sure you check this slot before registering for conflicting events.`,
                  author: 'Registrar System',
                  category: blockType.toUpperCase(),
                  date: 'Academic Timetable'
                });
              }
            }}
          >
            {blockTitle}
          </div>
        </div>
      );
    });
  };

  // Tab Filtering
  const staticNotices = [
    {
      title: 'Placement Drive Registration Open',
      desc: 'All final year students must register by Nov 15. Guidelines and company list details available...',
      content: 'All final year students are requested to register for the upcoming Placement Drive by November 15th. Detailed guidelines, company lists, and interview formats are available at the placement cell office. Registration must be completed online.',
      author: 'Placement Office',
      category: 'Academic',
      date: 'Nov 01, 2024'
    },
    {
      title: 'New Library Timing Guidelines',
      desc: 'Library open 8:00 AM to midnight on weekdays. Entry after 10 PM requires ID...',
      content: 'Starting Monday, the Central Library will remain open from 8:00 AM to 12:00 midnight on weekdays. Entry after 10:00 PM requires scanning a valid Student ID card at the security turnstiles.',
      author: 'Library Director',
      category: 'Admin',
      date: 'Nov 02, 2024'
    },
    {
      title: 'Hostel Curfew Update',
      desc: 'Curfew set at 10:30 PM. Late entries require warden\'s written approval...',
      content: 'All hostel inmates must comply with the night curfew timings of 10:30 PM. Late entries due to labs or library sessions must be approved in writing by the Warden beforehand.',
      author: 'Dean Student Affairs',
      category: 'Admin',
      date: 'Oct 28, 2024'
    }
  ];

  const staticEmails = [
    {
      title: "Dean's Weekly Digest",
      desc: 'Registration deadline for winter semester electives extended to November 10th...',
      content: 'Dear Students, please note that the registration deadline for winter semester electives has been extended to November 10th. Make sure to complete your registration in the student portal. Also, respect curfew timings of 10:30 PM in hostels.',
      author: "Dean's Office <dean@campus.edu>",
      category: 'Admin',
      date: 'Nov 03, 2024'
    },
    {
      title: 'Cultural Festival & Food Stalls',
      desc: 'Annual fest is next Saturday. Live bands and games starting at 12:00 PM...',
      content: 'Hey everyone! The annual cultural fest is next Saturday. We will have food stalls, live bands, and games starting at 12:00 PM. Event registrations are free. Check it out!',
      author: 'Student Council <council@campus.edu>',
      category: 'Club',
      date: 'Nov 04, 2024'
    }
  ];

  const filteredItems = () => {
    const list = activeTab === 'notices' ? staticNotices : staticEmails;
    if (!searchQuery.trim()) return list;
    
    return list.filter(item => 
      item.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.content.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.category.toLowerCase().includes(searchQuery.toLowerCase())
    );
  };

  return (
    <div className="relative min-h-screen w-full overflow-hidden bg-[#09090b]">
      {/* Background blobs */}
      <div className="absolute top-[-10%] left-[-10%] w-[500px] height-[500px] rounded-full bg-violet-600/10 blur-[150px] pointer-events-none"></div>
      <div className="absolute bottom-[-10%] right-[-10%] w-[500px] height-[500px] rounded-full bg-sky-600/10 blur-[150px] pointer-events-none"></div>

      {/* ==================== LOGIN VIEW ==================== */}
      {view === 'login' && (
        <div className="flex min-h-screen items-center justify-center p-4 bg-[radial-gradient(circle_at_center,rgba(25,18,50,0.3)_0%,rgba(9,9,11,0.95)_100%)]">
          <div className="relative w-full max-w-md rounded-3xl border border-white/5 bg-slate-950/45 p-8 backdrop-blur-2xl shadow-2xl flex flex-col gap-6">
            
            <div className="flex flex-col items-center gap-2 text-center">
              <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-sky-400 to-violet-500 flex items-center justify-center shadow-lg shadow-sky-500/10 animate-pulse">
                <GraduationCap className="w-9 h-9 text-white" />
              </div>
              <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-sky-400 via-violet-400 to-pink-400 bg-clip-text text-transparent mt-2">CampusFlow</h2>
              <p className="text-xs text-slate-400">Autonomous Student Body Assistant Portal</p>
            </div>

            <form onSubmit={handleSignIn} className="flex flex-col gap-4">
              <div className="flex flex-col gap-2">
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Email Address</label>
                <div className="relative flex items-center">
                  <Mail className="absolute left-3 w-5 h-5 text-slate-500" />
                  <input 
                    type="email" 
                    placeholder="student@campus.edu"
                    className="w-full bg-slate-900/40 border border-white/5 rounded-xl py-3 pl-10 pr-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/30 transition-all"
                    value={loginEmail}
                    onChange={(e) => setLoginEmail(e.target.value)}
                  />
                </div>
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Password</label>
                <div className="relative flex items-center">
                  <Lock className="absolute left-3 w-5 h-5 text-slate-500" />
                  <input 
                    type="password" 
                    placeholder="••••••••"
                    className="w-full bg-slate-900/40 border border-white/5 rounded-xl py-3 pl-10 pr-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/30 transition-all"
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                  />
                </div>
              </div>

              <button type="submit" className="w-full bg-gradient-to-r from-sky-400 to-violet-500 text-white font-bold py-3.5 rounded-xl shadow-lg shadow-sky-500/10 hover:shadow-violet-500/20 hover:scale-[1.01] active:scale-[1] transition-all flex items-center justify-center gap-2 cursor-pointer mt-2 text-sm">
                <span>Sign In</span>
                <ChevronRight className="w-4 h-4" />
              </button>
            </form>

            <p className="text-center text-xs text-slate-500 mt-2">
              Don't have an account?{' '}
              <button onClick={() => setView('register')} className="text-sky-400 font-semibold hover:underline cursor-pointer">
                Create one now
              </button>
            </p>
          </div>
        </div>
      )}

      {/* ==================== REGISTER VIEW ==================== */}
      {view === 'register' && (
        <div className="flex min-h-screen items-center justify-center p-4 bg-[radial-gradient(circle_at_center,rgba(25,18,50,0.3)_0%,rgba(9,9,11,0.95)_100%)]">
          <div className="relative w-full max-w-md rounded-3xl border border-white/5 bg-slate-950/45 p-8 backdrop-blur-2xl shadow-2xl flex flex-col gap-6">
            
            <div className="flex flex-col items-center gap-1 text-center">
              <h2 className="text-2xl font-extrabold tracking-tight text-slate-200">Register Student Profile</h2>
              <p className="text-xs text-slate-400">Join the CampusFlow agent operations system</p>
            </div>

            <form onSubmit={handleSignUp} className="flex flex-col gap-4">
              <div className="flex flex-col gap-2">
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Full Name</label>
                <div className="relative flex items-center">
                  <User className="absolute left-3 w-5 h-5 text-slate-500" />
                  <input 
                    type="text" 
                    placeholder="Rahul Sen"
                    className="w-full bg-slate-900/40 border border-white/5 rounded-xl py-3 pl-10 pr-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/30 transition-all"
                    value={regName}
                    onChange={(e) => setRegName(e.target.value)}
                  />
                </div>
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Email Address</label>
                <div className="relative flex items-center">
                  <Mail className="absolute left-3 w-5 h-5 text-slate-500" />
                  <input 
                    type="email" 
                    placeholder="rahul@campus.edu"
                    className="w-full bg-slate-900/40 border border-white/5 rounded-xl py-3 pl-10 pr-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/30 transition-all"
                    value={regEmail}
                    onChange={(e) => setRegEmail(e.target.value)}
                  />
                </div>
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Student ID</label>
                <div className="relative flex items-center">
                  <GraduationCap className="absolute left-3 w-5 h-5 text-slate-500" />
                  <input 
                    type="text" 
                    placeholder="STU003"
                    className="w-full bg-slate-900/40 border border-white/5 rounded-xl py-3 pl-10 pr-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/30 transition-all"
                    value={regStudentId}
                    onChange={(e) => setRegStudentId(e.target.value)}
                  />
                </div>
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Password</label>
                <div className="relative flex items-center">
                  <Lock className="absolute left-3 w-5 h-5 text-slate-500" />
                  <input 
                    type="password" 
                    placeholder="Create a strong password"
                    className="w-full bg-slate-900/40 border border-white/5 rounded-xl py-3 pl-10 pr-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/30 transition-all"
                    value={regPassword}
                    onChange={(e) => setRegPassword(e.target.value)}
                  />
                </div>
              </div>

              <div className="flex flex-col gap-2">
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Registration Invite Code</label>
                <input
                  type="password"
                  placeholder="Required in production"
                  className="w-full bg-slate-900/40 border border-white/5 rounded-xl py-3 px-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/30 transition-all"
                  value={regInviteCode}
                  onChange={(e) => setRegInviteCode(e.target.value)}
                />
                <span className="text-[10px] text-slate-500">Your campus administrator will provide this code when production signup is enabled.</span>
              </div>

              <button type="submit" className="w-full bg-gradient-to-r from-sky-400 to-violet-500 text-white font-bold py-3.5 rounded-xl hover:scale-[1.01] transition-all flex items-center justify-center gap-2 cursor-pointer mt-2 text-sm">
                <span>Create Profile</span>
                <CheckCircle className="w-4 h-4" />
              </button>
            </form>

            <p className="text-center text-xs text-slate-500 mt-2">
              Already have a profile?{' '}
              <button onClick={() => setView('login')} className="text-sky-400 font-semibold hover:underline cursor-pointer">
                Sign In
              </button>
            </p>
          </div>
        </div>
      )}

      {/* ==================== DASHBOARD VIEW ==================== */}
      {view === 'dashboard' && currentUser && (
        <div className="flex flex-col h-screen">
          {/* Header */}
          <header className="flex justify-between items-center px-8 py-3.5 bg-slate-950/60 backdrop-blur-xl border-b border-white/5 z-10">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-sky-400 to-violet-500 flex items-center justify-center shadow-lg shadow-sky-500/10">
                <GraduationCap className="w-5 h-5 text-white" />
              </div>
              <span className="font-extrabold tracking-tight text-slate-200">CampusFlow</span>
            </div>
            
            <div className="flex items-center gap-4">
              <div className="hidden md:flex items-center gap-2 bg-white/5 px-3 py-1.5 rounded-full border border-white/5 text-xs text-slate-400">
                <span className="w-2 h-2 bg-emerald-400 rounded-full animate-ping shadow-[0_0_8px_#34d399]"></span>
                <span>AI Agent Connected</span>
              </div>
              <button 
                onClick={handleLogout}
                className="flex items-center gap-2 border border-red-500/20 hover:bg-red-500/10 text-red-400 px-3.5 py-1.5 rounded-full text-xs font-bold cursor-pointer transition-all"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>Log Out</span>
              </button>
            </div>
          </header>

          {/* Grid Container */}
          <div className="flex-1 grid grid-cols-1 md:grid-cols-[290px_1fr_340px] gap-4 p-4 max-w-[1650px] mx-auto w-full overflow-hidden h-[calc(100vh-70px)]">
            
            {/* Left Sidebar: Profile & timetable */}
            <div className="rounded-2xl border border-white/5 bg-slate-950/20 backdrop-blur-xl flex flex-col overflow-hidden">
              <div className="px-5 py-4 border-b border-white/5 flex items-center gap-2 font-bold text-xs uppercase tracking-widest text-sky-400">
                <User className="w-4 h-4" />
                <span>Student Center</span>
              </div>

              <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-5">
                {/* Profile card */}
                <div className="bg-white/5 rounded-2xl border border-white/5 p-4 flex items-center gap-3">
                  <div className="w-12 h-12 rounded-full bg-gradient-to-tr from-sky-400 to-violet-500 text-white font-extrabold flex items-center justify-center text-lg shadow-lg">
                    {currentUser.initials}
                  </div>
                  <div className="flex flex-col">
                    <span className="font-extrabold text-sm text-slate-200">{currentUser.name}</span>
                    <span className="text-[10px] font-mono font-bold text-sky-400">{currentUser.studentId}</span>
                  </div>
                </div>

                {/* Calendar grid */}
                <div className="flex flex-col gap-2.5">
                  <div className="flex justify-between items-center text-xs font-bold text-slate-400">
                    <span className="flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5 text-violet-400" />
                      <span>FRIDAY, NOV 8TH</span>
                    </span>
                    <span className="text-[10px] text-violet-400 font-bold uppercase tracking-wider">Timetable</span>
                  </div>
                  <div className="rounded-2xl border border-white/5 bg-white/10 p-3 flex flex-col gap-2.5">
                    {renderCalendarGrid()}
                  </div>
                </div>

                {/* Registered List */}
                <div className="flex flex-col gap-2">
                  <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">Active Event Registrations</span>
                  <div className="flex flex-col gap-2">
                    {registrations.length === 0 ? (
                      <div className="text-center text-xs text-slate-500 border border-dashed border-white/5 rounded-xl p-4 italic">
                        No active registrations
                      </div>
                    ) : (
                      registrations.map((reg, idx) => (
                        <div 
                          key={idx}
                          onClick={() => setSelectedItem({
                            title: `Event Registration: ${reg.event_id}`,
                            content: `You are successfully registered for event ID: ${reg.event_id}. You can query this event in the chat to see details like venue, timing, and description.`,
                            author: 'Registrar',
                            category: reg.status.toUpperCase(),
                            date: `Registered on ${new Date(reg.registered_at).toLocaleDateString()}`
                          })}
                          className="flex justify-between items-center border-l-2 border-emerald-400 bg-white/5 border border-white/5 p-3 rounded-xl cursor-pointer hover:bg-white/10 transition-all"
                        >
                          <div className="flex flex-col gap-0.5">
                            <span className="font-bold text-xs text-slate-200">{reg.event_id}</span>
                            <span className="text-[10px] text-slate-500">{new Date(reg.registered_at).toLocaleDateString()}</span>
                          </div>
                          <span className="text-[9px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                            {reg.status.toUpperCase()}
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Middle panel: Chat Window */}
            <div className="rounded-2xl border border-white/5 bg-slate-950/20 backdrop-blur-xl flex flex-col overflow-hidden">
              <div className="px-5 py-4 border-b border-white/5 flex justify-between items-center">
                <div className="flex items-center gap-2 font-bold text-xs uppercase tracking-widest text-sky-400">
                  <Sparkles className="w-4 h-4" />
                  <span>AI Assistant Chat</span>
                </div>
                <span className="text-[10px] font-mono text-slate-500 bg-white/5 border border-white/5 px-2 py-1 rounded-md">
                  {activeModel}
                </span>
              </div>

              {/* Chat Feed */}
              <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-4">
                {chatMessages.map((msg, idx) => (
                  <div 
                    key={idx}
                    className={`flex gap-3 max-w-[85%] ${msg.sender === 'student' ? 'self-end flex-row-reverse' : 'self-start'}`}
                  >
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center text-xs flex-shrink-0 border ${
                      msg.sender === 'student' 
                        ? 'bg-sky-500/10 border-sky-500/20 text-sky-400' 
                        : 'bg-violet-500/10 border-violet-500/20 text-violet-400'
                    }`}>
                      {msg.sender === 'student' ? <User className="w-4 h-4" /> : <GraduationCap className="w-4 h-4" />}
                    </div>
                    
                    <div className="flex flex-col gap-1.5">
                      <div 
                        className={`rounded-2xl border p-3.5 text-sm leading-relaxed ${
                          msg.sender === 'student'
                            ? 'bg-gradient-to-br from-sky-400/10 to-violet-500/5 border-sky-500/20 text-slate-200 rounded-tr-none'
                            : 'bg-slate-900/60 border-white/5 text-slate-300 rounded-tl-none'
                        }`}
                        dangerouslySetInnerHTML={{
                          __html: msg.text.replace(/\n/g, '<br />').replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                        }}
                      />

                      {/* Tracing execution details */}
                      {msg.metadata && msg.metadata.tools_used && msg.metadata.tools_used.length > 0 && (
                        <div className="rounded-xl border border-violet-500/20 bg-slate-950/60 overflow-hidden text-xs max-w-full">
                          <button 
                            onClick={() => setExpandedTraceIndex(expandedTraceIndex === idx ? null : idx)}
                            className="flex justify-between items-center w-full px-3 py-2 bg-violet-500/5 hover:bg-violet-500/10 text-violet-400 font-bold cursor-pointer transition-all"
                          >
                            <span className="flex items-center gap-1.5">
                              <Info className="w-3.5 h-3.5" />
                              <span>Agent Execution Trace</span>
                            </span>
                            <ChevronDown className={`w-3.5 h-3.5 transition-transform ${expandedTraceIndex === idx ? 'rotate-180' : 'rotate-0'}`} />
                          </button>
                          {expandedTraceIndex === idx && (
                            <div className="p-3 border-t border-violet-500/10 font-mono text-[10px] text-slate-400 flex flex-col gap-1">
                              <div><strong>Invocations:</strong> {msg.metadata.iterations} cycles</div>
                              <div className="flex flex-wrap gap-1 items-center mt-1">
                                <strong>Tools Called:</strong> 
                                {msg.metadata.tools_used.map((t, tIdx) => (
                                  <span key={tIdx} className="bg-sky-500/10 text-sky-400 px-1.5 py-0.5 rounded border border-sky-500/20">
                                    {t}
                                  </span>
                                ))}
                              </div>
                              <div className="mt-1"><strong>Session:</strong> {msg.metadata.session_id}</div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                
                {isTyping && (
                  <div className="flex gap-3 max-w-[85%] self-start">
                    <div className="w-8 h-8 rounded-full bg-violet-500/10 border border-violet-500/20 text-violet-400 flex items-center justify-center text-xs flex-shrink-0">
                      <GraduationCap className="w-4 h-4" />
                    </div>
                    <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-3 flex items-center gap-1">
                      <Loader2 className="w-4 h-4 text-violet-400 animate-spin" />
                      <span className="text-xs text-slate-500 font-semibold">Agent reasoning...</span>
                    </div>
                  </div>
                )}
                
                <div ref={messagesEndRef} />
              </div>

              {/* Chat Inputs */}
              <div className="chat-input-area border-t border-white/5 p-4 flex flex-col gap-3">
                <div className="chat-suggestions flex gap-2 overflow-x-auto pb-1">
                  <button onClick={() => applySuggestion('What events are happening this month?')} className="bg-white/5 border border-white/5 hover:bg-white/10 text-slate-300 text-xs px-3 py-1.5 rounded-full transition-all cursor-pointer whitespace-nowrap">
                    Events this month
                  </button>
                  <button onClick={() => applySuggestion("Is there anything from the Dean's office this week?")} className="bg-white/5 border border-white/5 hover:bg-white/10 text-slate-300 text-xs px-3 py-1.5 rounded-full transition-all cursor-pointer whitespace-nowrap">
                    Dean's office announcements
                  </button>
                  <button onClick={() => applySuggestion('Register me for the IoT Workshop next Friday')} className="bg-white/5 border border-white/5 hover:bg-white/10 text-slate-300 text-xs px-3 py-1.5 rounded-full transition-all cursor-pointer whitespace-nowrap">
                    Register for IoT Workshop
                  </button>
                  <button onClick={() => applySuggestion('Am I free Saturday afternoon?')} className="bg-white/5 border border-white/5 hover:bg-white/10 text-slate-300 text-xs px-3 py-1.5 rounded-full transition-all cursor-pointer whitespace-nowrap">
                    Check Saturday schedule
                  </button>
                </div>

                <div className="input-wrapper flex gap-2">
                  <input 
                    type="text" 
                    placeholder="Ask about noticeboards, deadlines, registrations..."
                    className="flex-1 bg-white/5 border border-white/5 rounded-xl py-3 px-4 text-sm text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/20 transition-all"
                    value={inputMessage}
                    onChange={(e) => setInputMessage(e.target.value)}
                    onKeyDown={handleKeyDown}
                  />
                  <button 
                    onClick={sendMessage}
                    className="bg-gradient-to-r from-sky-400 to-violet-500 hover:shadow-lg hover:shadow-violet-500/20 text-white p-3.5 rounded-xl transition-all cursor-pointer"
                  >
                    <Send className="w-5 h-5" />
                  </button>
                </div>
              </div>
            </div>

            {/* Right Sidebar: Noticeboard & emails with live search */}
            <div className="rounded-2xl border border-white/5 bg-slate-950/20 backdrop-blur-xl flex flex-col overflow-hidden">
              <div className="flex border-b border-white/5">
                <button 
                  onClick={() => setActiveTab('notices')} 
                  className={`flex-1 py-4 text-center text-xs font-bold uppercase tracking-widest border-b-2 transition-all ${
                    activeTab === 'notices' ? 'border-sky-400 text-sky-400' : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  Noticeboard
                </button>
                <button 
                  onClick={() => setActiveTab('emails')} 
                  className={`flex-1 py-4 text-center text-xs font-bold uppercase tracking-widest border-b-2 transition-all ${
                    activeTab === 'emails' ? 'border-sky-400 text-sky-400' : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  Emails
                </button>
              </div>

              <div className="p-4 flex-1 overflow-y-auto flex flex-col gap-3">
                {/* Search */}
                <div className="relative flex items-center">
                  <Search className="absolute left-3 w-4 h-4 text-slate-500" />
                  <input 
                    type="text" 
                    placeholder="Search noticeboard / digests..."
                    className="w-full bg-white/5 border border-white/5 rounded-xl py-2.5 pl-9 pr-4 text-xs text-slate-200 outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500/20 transition-all"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                </div>

                <div className="flex flex-col gap-2.5 mt-1">
                  {filteredItems().map((item, idx) => (
                    <div 
                      key={idx}
                      onClick={() => setSelectedItem(item)}
                      className="border border-white/5 bg-white/5 rounded-2xl p-4 flex flex-col gap-2 hover:bg-white/10 hover:border-sky-500/20 hover:scale-[1.01] transition-all cursor-pointer shadow-lg"
                    >
                      <h4 className="font-extrabold text-xs text-slate-200 line-clamp-1">{item.title}</h4>
                      <p className="text-[11px] text-slate-400 leading-normal line-clamp-2">{item.desc}</p>
                      <div className="flex justify-between items-center text-[10px] text-slate-500 font-bold uppercase tracking-wider mt-1">
                        <span className="bg-sky-500/10 text-sky-400 border border-sky-500/20 rounded px-2 py-0.5">{item.category}</span>
                        <span>{item.date.split(',')[0]}</span>
                      </div>
                    </div>
                  ))}
                  {filteredItems().length === 0 && (
                    <div className="text-center text-xs text-slate-500 italic p-6">
                      No matching records found
                    </div>
                  )}
                </div>
              </div>
            </div>

          </div>
        </div>
      )}

      {/* ==================== POPUP DETAILS MODAL ==================== */}
      {selectedItem && (
        <div 
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedItem(null);
          }}
          className="fixed inset-0 bg-black/85 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        >
          <div className="w-full max-w-lg rounded-2xl border border-white/10 bg-slate-900 p-6 flex flex-col gap-4 shadow-2xl relative">
            <button 
              onClick={() => setSelectedItem(null)}
              className="absolute right-4 top-4 text-slate-400 hover:text-slate-200 text-sm cursor-pointer"
            >
              ✕
            </button>
            <h3 className="font-extrabold text-slate-100 text-lg leading-tight mt-2">{selectedItem.title}</h3>
            
            <p className="text-sm text-slate-300 leading-relaxed border-t border-b border-white/5 py-4 my-1">
              {selectedItem.content}
            </p>

            <div className="grid grid-cols-2 gap-4 bg-white/5 border border-white/5 p-3.5 rounded-xl text-[11px] leading-tight">
              <div className="flex flex-col gap-1">
                <span className="text-[9px] font-bold text-slate-500 uppercase tracking-widest">Origin / Publisher</span>
                <span className="font-bold text-slate-200">{selectedItem.author}</span>
              </div>
              <div className="flex flex-col gap-1">
                <span className="text-[9px] font-bold text-slate-500 uppercase tracking-widest">Classification & Date</span>
                <span className="font-bold text-slate-200">{selectedItem.category} ({selectedItem.date})</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
