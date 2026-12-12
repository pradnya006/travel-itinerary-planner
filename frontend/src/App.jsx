import { useEffect, useState } from 'react';
import {
  Calendar,
  Compass,
  DollarSign,
  Loader2,
  MapPin,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
  Users,
  Utensils,
  Bed,
  Car,
  Camera,
  CheckCircle2,
  LogOut,
  LogIn,
} from 'lucide-react';
import {
  deleteItinerary,
  fetchSavedItineraries,
  generateItinerary,
  refineDay,
  saveItinerary,
} from './lib/api';
import { isSupabaseConfigured, supabase } from './lib/supabase';

const INTEREST_OPTIONS = [
  'Sightseeing',
  'Local Food',
  'Culture & Museums',
  'Nature & Parks',
  'Adventure',
  'Nightlife',
  'Shopping',
  'Relaxation',
];

const CATEGORY_META = {
  attraction: { label: 'Attraction', icon: Camera, color: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  dining: { label: 'Dining', icon: Utensils, color: 'bg-amber-50 text-amber-700 border-amber-200' },
  accommodation: { label: 'Stay', icon: Bed, color: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  transportation: { label: 'Transit', icon: Car, color: 'bg-sky-50 text-sky-700 border-sky-200' },
};

export default function App() {
  const [user, setUser] = useState(null);
  const [authEmail, setAuthEmail] = useState('');
  const [authPassword, setAuthPassword] = useState('');
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [authMode, setAuthMode] = useState('signin');
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState('');
  const [authSuccess, setAuthSuccess] = useState('');

  const [form, setForm] = useState({
    destination: 'Kyoto, Japan',
    start_date: '2026-05-01',
    end_date: '2026-05-03',
    budget: 1200,
    currency: 'USD',
    travel_style: 'balanced',
    group_size: 2,
    interests: ['Sightseeing', 'Local Food', 'Culture & Museums'],
    special_notes: '',
  });

  const [itinerary, setItinerary] = useState(null);
  const [savedTrips, setSavedTrips] = useState([]);
  const [activeDayIndex, setActiveDayIndex] = useState(0);
  const [refinePrompt, setRefinePrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [refining, setRefining] = useState(false);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    if (supabase) {
      supabase.auth.getUser().then(({ data }) => {
        setUser(data?.user ?? null);
      });
      const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
        setUser(session?.user ?? null);
      });
      return () => listener.subscription.unsubscribe();
    }
  }, []);

  useEffect(() => {
    loadSavedTrips();
  }, [user]);

  async function loadSavedTrips() {
    try {
      const res = await fetchSavedItineraries(user?.id);
      setSavedTrips(res.items || []);
    } catch {
      // Backend might not be running yet
    }
  }

  function toggleInterest(interest) {
    setForm((prev) => ({
      ...prev,
      interests: prev.interests.includes(interest)
        ? prev.interests.filter((i) => i !== interest)
        : [...prev.interests, interest],
    }));
  }

  async function handleGenerate(e) {
    e.preventDefault();
    setLoading(true);
    setErrorMsg('');
    setStatusMsg('');
    try {
      const data = await generateItinerary({
        ...form,
        budget: Number(form.budget),
        group_size: Number(form.group_size),
      });
      setItinerary(data);
      setActiveDayIndex(0);
      setStatusMsg('Itinerary generated! You can refine any day or save it.');
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleRefineDay(e) {
    e.preventDefault();
    if (!itinerary || !refinePrompt.trim()) return;
    const currentDay = itinerary.days[activeDayIndex];
    setRefining(true);
    setErrorMsg('');
    try {
      const updatedDay = await refineDay({
        destination: itinerary.destination,
        day_plan: currentDay,
        instruction: refinePrompt,
        travel_style: itinerary.travel_style,
        currency: itinerary.currency,
        group_size: itinerary.group_size,
      });
      const updatedDays = [...itinerary.days];
      updatedDays[activeDayIndex] = updatedDay;
      setItinerary({ ...itinerary, days: updatedDays });
      setRefinePrompt('');
      setStatusMsg(`Day ${currentDay.day_number} updated!`);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setRefining(false);
    }
  }

  async function handleSaveTrip() {
    if (!itinerary) return;
    setSaving(true);
    setErrorMsg('');
    try {
      await saveItinerary({
        title: itinerary.title,
        destination: itinerary.destination,
        start_date: form.start_date,
        end_date: form.end_date,
        budget: Number(form.budget),
        travel_style: itinerary.travel_style,
        group_size: itinerary.group_size,
        itinerary_data: itinerary,
        user_id: user?.id || null,
      });
      setStatusMsg('Trip saved successfully!');
      await loadSavedTrips();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDeleteTrip(id) {
    try {
      await deleteItinerary(id);
      await loadSavedTrips();
    } catch (err) {
      setErrorMsg(err.message);
    }
  }

  async function handleAuthSubmit(e) {
    e.preventDefault();
    if (!supabase) return;
    setAuthLoading(true);
    setAuthError('');
    setAuthSuccess('');
    try {
      if (authMode === 'signin') {
        const { error } = await supabase.auth.signInWithPassword({
          email: authEmail,
          password: authPassword,
        });
        if (error) {
          setAuthError(error.message);
        } else {
          setShowAuthModal(false);
          setAuthEmail('');
          setAuthPassword('');
        }
      } else {
        const { data, error } = await supabase.auth.signUp({
          email: authEmail,
          password: authPassword,
        });
        if (error) {
          setAuthError(error.message);
        } else if (data?.session) {
          setShowAuthModal(false);
          setAuthEmail('');
          setAuthPassword('');
        } else {
          setAuthSuccess('Account created! Check your email to confirm, then sign in.');
        }
      }
    } finally {
      setAuthLoading(false);
    }
  }

  const currentDay = itinerary?.days?.[activeDayIndex];

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Navbar */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-indigo-600 flex items-center justify-center text-white">
              <Compass className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-slate-900 leading-tight">VoyageAI</h1>
              <p className="text-xs text-slate-500">Personalized Travel Itinerary Planner</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {isSupabaseConfigured ? (
              user ? (
                <div className="flex items-center gap-3">
                  <span className="text-sm text-slate-600 hidden sm:inline">{user.email}</span>
                  <button
                    onClick={() => supabase.auth.signOut()}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <LogOut className="w-4 h-4" /> Sign Out
                  </button>
                </div>
              ) : (
                <button
                  onClick={() => setShowAuthModal(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium bg-slate-900 text-white hover:bg-slate-800"
                >
                  <LogIn className="w-4 h-4" /> Sign In
                </button>
              )
            ) : (
              <span className="text-xs px-2.5 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200">
                Guest Mode (Local)
              </span>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 grid grid-cols-1 lg:grid-cols-12 gap-6 flex-1">
        {/* Left Sidebar: Trip Builder + Saved Trips */}
        <aside className="lg:col-span-4 space-y-6">
          <form
            onSubmit={handleGenerate}
            className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4"
          >
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-indigo-600" />
              <h2 className="font-semibold text-slate-900">Smart Trip Builder</h2>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Destination</label>
              <div className="relative">
                <MapPin className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  required
                  value={form.destination}
                  onChange={(e) => setForm({ ...form, destination: e.target.value })}
                  className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="e.g. Kyoto, Japan"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Start Date</label>
                <input
                  type="date"
                  required
                  value={form.start_date}
                  onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">End Date</label>
                <input
                  type="date"
                  required
                  value={form.end_date}
                  onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Budget ({form.currency})
                </label>
                <div className="relative">
                  <DollarSign className="w-4 h-4 text-slate-400 absolute left-2.5 top-2.5" />
                  <input
                    type="number"
                    min="50"
                    required
                    value={form.budget}
                    onChange={(e) => setForm({ ...form, budget: e.target.value })}
                    className="w-full pl-8 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Group Size</label>
                <div className="relative">
                  <Users className="w-4 h-4 text-slate-400 absolute left-2.5 top-2.5" />
                  <input
                    type="number"
                    min="1"
                    max="50"
                    required
                    value={form.group_size}
                    onChange={(e) => setForm({ ...form, group_size: e.target.value })}
                    className="w-full pl-8 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Travel Style</label>
              <select
                value={form.travel_style}
                onChange={(e) => setForm({ ...form, travel_style: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
              >
                <option value="budget">Budget</option>
                <option value="balanced">Balanced</option>
                <option value="relaxed">Relaxed</option>
                <option value="adventure">Adventure</option>
                <option value="romantic">Romantic</option>
                <option value="luxury">Luxury</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1.5">Interests</label>
              <div className="flex flex-wrap gap-1.5">
                {INTEREST_OPTIONS.map((interest) => {
                  const active = form.interests.includes(interest);
                  return (
                    <button
                      key={interest}
                      type="button"
                      onClick={() => toggleInterest(interest)}
                      className={`px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                        active
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                      }`}
                    >
                      {interest}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Special Notes (Optional)
              </label>
              <textarea
                rows={2}
                value={form.special_notes}
                onChange={(e) => setForm({ ...form, special_notes: e.target.value })}
                placeholder="Vegetarian food, kid-friendly, wheelchair access..."
                className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-sm flex items-center justify-center gap-2 disabled:opacity-60 transition"
            >
              {loading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> Generating Itinerary...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" /> Generate AI Itinerary
                </>
              )}
            </button>
          </form>

          {/* Saved Trips */}
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <h3 className="font-semibold text-slate-900 text-sm mb-3">Saved Trips ({savedTrips.length})</h3>
            {savedTrips.length === 0 ? (
              <p className="text-xs text-slate-500">No saved trips yet. Generate and save one!</p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {savedTrips.map((trip) => (
                  <div
                    key={trip.id}
                    className="p-3 rounded-xl border border-slate-200 hover:border-indigo-300 flex items-center justify-between gap-2 bg-slate-50/50"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setItinerary(trip.itinerary_data);
                        setActiveDayIndex(0);
                      }}
                      className="text-left flex-1 min-w-0"
                    >
                      <p className="text-sm font-medium text-slate-900 truncate">{trip.title}</p>
                      <p className="text-xs text-slate-500">
                        {trip.destination} • {trip.start_date}
                      </p>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteTrip(trip.id)}
                      className="p-1.5 text-slate-400 hover:text-red-600 rounded-lg"
                      title="Delete trip"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </aside>

        {/* Right Main Area: Itinerary Viewer */}
        <section className="lg:col-span-8 space-y-5">
          {errorMsg && (
            <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
              {errorMsg}
            </div>
          )}
          {statusMsg && (
            <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" /> {statusMsg}
            </div>
          )}

          {!itinerary ? (
            <div className="bg-white rounded-2xl border border-dashed border-slate-300 p-12 text-center">
              <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-4">
                <Calendar className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900">Ready to plan your next trip?</h3>
              <p className="text-sm text-slate-500 max-w-md mx-auto mt-1">
                Fill in your destination, budget, dates, and interests on the left to generate a
                personalized, day-by-day AI travel itinerary.
              </p>
            </div>
          ) : (
            <div className="space-y-5">
              {/* Overview Card */}
              <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <h2 className="text-2xl font-bold text-slate-900">{itinerary.title}</h2>
                    <p className="text-sm text-slate-600 mt-1">{itinerary.overview}</p>
                  </div>
                  <button
                    onClick={handleSaveTrip}
                    disabled={saving}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-medium disabled:opacity-60"
                  >
                    {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                    Save Trip
                  </button>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-5 pt-5 border-t border-slate-100">
                  <div className="p-3 rounded-xl bg-slate-50">
                    <p className="text-xs text-slate-500">Duration</p>
                    <p className="font-semibold text-slate-900">{itinerary.duration_days} Days</p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50">
                    <p className="text-xs text-slate-500">Est. Total Cost</p>
                    <p className="font-semibold text-slate-900">
                      {itinerary.total_estimated_cost} {itinerary.currency}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50">
                    <p className="text-xs text-slate-500">Travel Style</p>
                    <p className="font-semibold text-slate-900 capitalize">{itinerary.travel_style}</p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50">
                    <p className="text-xs text-slate-500">Travelers</p>
                    <p className="font-semibold text-slate-900">{itinerary.group_size}</p>
                  </div>
                </div>
              </div>

              {/* Day Tabs */}
              <div className="flex gap-2 overflow-x-auto pb-1">
                {itinerary.days.map((day, idx) => (
                  <button
                    key={day.day_number}
                    onClick={() => setActiveDayIndex(idx)}
                    className={`px-4 py-2 rounded-xl text-sm font-medium whitespace-nowrap border transition ${
                      idx === activeDayIndex
                        ? 'bg-indigo-600 text-white border-indigo-600 shadow-sm'
                        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    Day {day.day_number} • {day.date}
                  </button>
                ))}
              </div>

              {/* Active Day Details */}
              {currentDay && (
                <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-lg font-bold text-slate-900">{currentDay.theme}</h3>
                      <p className="text-sm text-slate-600">{currentDay.summary}</p>
                    </div>
                    <span className="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                      Est. {currentDay.daily_estimated_cost} {itinerary.currency}
                    </span>
                  </div>

                  {/* Activities Timeline */}
                  <div className="space-y-3">
                    {currentDay.activities.map((act, i) => {
                      const meta = CATEGORY_META[act.category] || CATEGORY_META.attraction;
                      const Icon = meta.icon;
                      return (
                        <div
                          key={i}
                          className="p-4 rounded-xl border border-slate-200 hover:border-slate-300 transition flex flex-col sm:flex-row sm:items-start gap-4"
                        >
                          <div className="sm:w-24 shrink-0">
                            <span className="text-xs font-semibold text-indigo-600">{act.time}</span>
                            <p className="text-xs text-slate-400">{act.duration}</p>
                          </div>
                          <div className="flex-1 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-medium border ${meta.color}`}
                              >
                                <Icon className="w-3 h-3" /> {meta.label}
                              </span>
                              <h4 className="font-semibold text-slate-900 text-sm">{act.title}</h4>
                            </div>
                            <p className="text-sm text-slate-600">{act.description}</p>
                            <p className="text-xs text-slate-500 flex items-center gap-1">
                              <MapPin className="w-3 h-3" /> {act.location}
                            </p>
                          </div>
                          <div className="text-right shrink-0">
                            <span className="text-sm font-semibold text-slate-800">
                              {act.estimated_cost} {itinerary.currency}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {currentDay.tips && (
                    <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
                      <strong>Local Tip:</strong> {currentDay.tips}
                    </div>
                  )}

                  {/* Refine Day Form */}
                  <form onSubmit={handleRefineDay} className="pt-4 border-t border-slate-100 flex gap-2">
                    <input
                      type="text"
                      value={refinePrompt}
                      onChange={(e) => setRefinePrompt(e.target.value)}
                      placeholder={`Refine Day ${currentDay.day_number} (e.g., "Add a vegetarian dinner" or "Make afternoon more relaxed")`}
                      className="flex-1 px-3.5 py-2 text-sm border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                    <button
                      type="submit"
                      disabled={refining || !refinePrompt.trim()}
                      className="px-4 py-2 rounded-xl bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-medium text-sm inline-flex items-center gap-1.5 disabled:opacity-50"
                    >
                      {refining ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <RefreshCw className="w-4 h-4" />
                      )}
                      Refine Day
                    </button>
                  </form>
                </div>
              )}
            </div>
          )}
        </section>
      </main>

      {/* Auth Modal */}
      {showAuthModal && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl p-6 max-w-sm w-full space-y-4 shadow-xl">
            <div className="flex border-b border-slate-200">
              <button
                type="button"
                onClick={() => {
                  setAuthMode('signin');
                  setAuthError('');
                  setAuthSuccess('');
                }}
                className={`flex-1 pb-2.5 text-sm font-semibold border-b-2 transition ${
                  authMode === 'signin'
                    ? 'border-indigo-600 text-indigo-600'
                    : 'border-transparent text-slate-500 hover:text-slate-700'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setAuthMode('signup');
                  setAuthError('');
                  setAuthSuccess('');
                }}
                className={`flex-1 pb-2.5 text-sm font-semibold border-b-2 transition ${
                  authMode === 'signup'
                    ? 'border-indigo-600 text-indigo-600'
                    : 'border-transparent text-slate-500 hover:text-slate-700'
                }`}
              >
                Sign Up
              </button>
            </div>

            {authError && (
              <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                {authError}
              </div>
            )}
            {authSuccess && (
              <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs">
                {authSuccess}
              </div>
            )}

            <form onSubmit={handleAuthSubmit} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Email</label>
                <input
                  type="email"
                  required
                  placeholder="you@example.com"
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Password (min 6 characters)
                </label>
                <input
                  type="password"
                  required
                  minLength={6}
                  placeholder="••••••"
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <button
                type="submit"
                disabled={authLoading}
                className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium flex items-center justify-center gap-2 disabled:opacity-60"
              >
                {authLoading && <Loader2 className="w-4 h-4 animate-spin" />}
                {authMode === 'signin' ? 'Sign In' : 'Create Account'}
              </button>
            </form>

            <button
              type="button"
              onClick={() => {
                setShowAuthModal(false);
                setAuthError('');
                setAuthSuccess('');
              }}
              className="w-full text-xs text-slate-500 hover:text-slate-700"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
