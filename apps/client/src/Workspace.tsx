import React, {useCallback, useEffect, useState} from 'react';
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import {api, getApiBase, hours, setApiBase, type Project, type User} from './api';
import {
  categories,
  communityAction,
  dateLabel,
  localityLabel,
  opportunityKind,
  type Impact,
  type Message,
  type Opportunity,
} from './community-api';

type Tab = 'discover' | 'mine' | 'inbox';

type NativeReadiness = {
  status: string;
  blocker_count: number;
  coverage_percent: number;
  evidence_percent: number;
  stale: boolean;
  overdue: boolean;
  explanation?: string;
};

type NativeWaitlistRole = {
  role_id: string;
  role_title: string;
  slots: number;
  confirmed: number;
  held_offers: number;
  waiting_count: number;
  handoff: string;
  rule: string;
  my_entry: {id: string; status: string; position: number | null; expires_at: string | null} | null;
};

type NativeWaitlistView = {
  project_id: string;
  revision: number;
  roles: Record<string, NativeWaitlistRole>;
};

type NativeRoleInvitation = {
  id: string;
  project_id: string;
  revision: number;
  created_at: string;
  expires_at: string | null;
  rescue: boolean;
  role: {id: string; title: string; minutes: number};
  opportunity: Opportunity;
};

const TABS: {id: Tab; label: string}[] = [
  {id: 'discover', label: 'Discover'},
  {id: 'mine', label: 'My work'},
  {id: 'inbox', label: 'Inbox & offers'},
];

export default function Workspace() {
  const [booting, setBooting] = useState(true);
  const [user, setUser] = useState<User | null>(null);
  const [tab, setTab] = useState<Tab>('discover');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  // Auth & API host override state
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showServer, setShowServer] = useState(false);
  const [serverInput, setServerInput] = useState(() => getApiBase());

  // Discover state
  const [query, setQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [fitMax45, setFitMax45] = useState(false);
  const [fitOneOff, setFitOneOff] = useState(false);
  const [fitNoCost, setFitNoCost] = useState(false);
  const [fitTransit, setFitTransit] = useState(false);
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);

  // Detail state
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<Opportunity | null>(null);
  const [readiness, setReadiness] = useState<NativeReadiness | null>(null);
  const [waitlist, setWaitlist] = useState<NativeWaitlistView | null>(null);
  const [announceSubject, setAnnounceSubject] = useState('');
  const [announceBody, setAnnounceBody] = useState('');
  const [announceAudience, setAnnounceAudience] = useState<'confirmed' | 'everyone'>('confirmed');

  // My work + Inbox state
  const [myProjects, setMyProjects] = useState<Project[]>([]);
  const [impact, setImpact] = useState<Impact | null>(null);
  const [roleInvites, setRoleInvites] = useState<NativeRoleInvitation[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);

  const loadFeed = useCallback(
    async (
      qText: string,
      cat: string,
      fit: {max45?: boolean; oneOff?: boolean; noCost?: boolean; transit?: boolean} = {},
    ) => {
      const params = new URLSearchParams();
      if (qText.trim()) params.set('q', qText.trim());
      if (cat) params.set('category', cat);
      if (fit.max45) params.set('max_minutes', '45');
      if (fit.oneOff) params.set('commitment', 'one_off');
      if (fit.noCost) params.set('no_cost', 'true');
      if (fit.transit) params.set('transit_accessible', 'true');
      const qs = params.toString();
      const list = await api<Opportunity[]>(`/discover${qs ? `?${qs}` : ''}`);
      setOpportunities(list);
    },
    [],
  );

  const currentFit = {max45: fitMax45, oneOff: fitOneOff, noCost: fitNoCost, transit: fitTransit};

  const loadAccountData = useCallback(async () => {
    const [projects, im, invites, inbox] = await Promise.all([
      api<Project[]>('/projects'),
      api<Impact>('/impact'),
      api<NativeRoleInvitation[]>('/role-invitations'),
      api<Message[]>('/inbox'),
    ]);
    setMyProjects(projects);
    setImpact(im);
    setRoleInvites(invites);
    setMessages(inbox);
  }, []);

  const loadDetail = useCallback(async (pid: string) => {
    const [opp, mc, wl] = await Promise.all([
      api<Opportunity>(`/projects/${pid}/community`),
      api<NativeReadiness>(`/projects/${pid}/mission-control`).catch(() => null),
      api<NativeWaitlistView>(`/projects/${pid}/waitlist`).catch(() => null),
    ]);
    setDetail(opp);
    setReadiness(mc);
    setWaitlist(wl);
  }, []);

  useEffect(() => {
    let active = true;
    api<User>('/me')
      .then(async u => {
        if (!active) return;
        setUser(u);
        await Promise.all([loadFeed('', ''), loadAccountData()]);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setBooting(false);
      });
    return () => {
      active = false;
    };
  }, [loadAccountData, loadFeed]);

  const refreshActiveView = useCallback(async () => {
    if (!user) return;
    setBusy(true);
    setError('');
    try {
      if (selectedId) {
        await Promise.all([loadDetail(selectedId), loadAccountData()]);
      } else {
        await Promise.all([
          loadFeed(query, selectedCategory, {max45: fitMax45, oneOff: fitOneOff, noCost: fitNoCost, transit: fitTransit}),
          loadAccountData(),
        ]);
      }
    } catch (e) {
      setError((e as Error).message || 'Could not refresh right now.');
    } finally {
      setBusy(false);
    }
  }, [user, selectedId, query, selectedCategory, fitMax45, fitOneOff, fitNoCost, fitTransit, loadDetail, loadFeed, loadAccountData]);

  async function submitAuth() {
    setBusy(true);
    setError('');
    setNotice('');
    if (serverInput.trim()) setApiBase(serverInput);
    try {
      if (authMode === 'register') {
        const res = await api<User | {status: string; email: string}>('/auth/register', {
          name: name.trim(),
          email: email.trim(),
          password,
          confirmation_password: confirmPassword,
        });
        if ('status' in res && res.status === 'confirmation_required') {
          setNotice(`Confirmation email requested for ${res.email}. Confirm your address before signing in.`);
          setAuthMode('login');
          setBusy(false);
          return;
        }
        setUser(res as User);
      } else {
        const u = await api<User>('/auth/login', {email: email.trim(), password});
        setUser(u);
      }
      await Promise.all([loadFeed(query, selectedCategory, currentFit), loadAccountData()]);
    } catch (e) {
      setError((e as Error).message || 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    setBusy(true);
    try {
      await api('/auth/logout', {});
    } catch {
      // Clear local session view even if connection dropped.
    } finally {
      setUser(null);
      setDetail(null);
      setSelectedId(null);
      setMyProjects([]);
      setRoleInvites([]);
      setMessages([]);
      setBusy(false);
    }
  }

  async function openOpportunity(pid: string) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      setSelectedId(pid);
      await loadDetail(pid);
    } catch (e) {
      setError((e as Error).message || 'Could not open this opportunity.');
    } finally {
      setBusy(false);
    }
  }

  async function performRoleAction(action: string, data: Record<string, unknown>, successText: string) {
    if (!detail) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await communityAction(detail, action, data);
      await Promise.all([loadDetail(detail.id), loadAccountData()]);
      setNotice(successText);
    } catch (e) {
      setError((e as Error).message || 'Could not update this role.');
    } finally {
      setBusy(false);
    }
  }

  async function performWaitlistAction(payload: Record<string, unknown>, successText: string) {
    if (!detail) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api(`/projects/${detail.id}/waitlist`, payload);
      await Promise.all([loadDetail(detail.id), loadAccountData()]);
      setNotice(successText);
    } catch (e) {
      setError((e as Error).message || 'Could not update waitlist status.');
    } finally {
      setBusy(false);
    }
  }

  async function respondRoleInvite(invite: NativeRoleInvitation, accept: boolean) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api(`/projects/${invite.project_id}/community`, {
        revision: invite.revision,
        action: accept ? 'accept_role_invite' : 'decline_role_invite',
        data: {invitation_id: invite.id},
      });
      await Promise.all([loadAccountData(), loadFeed(query, selectedCategory, currentFit)]);
      setNotice(accept ? `Confirmed for ${invite.role.title}.` : `Declined invitation for ${invite.role.title}.`);
    } catch (e) {
      setError((e as Error).message || 'Could not respond to invitation.');
    } finally {
      setBusy(false);
    }
  }

  async function markMessageRead(messageId: string) {
    try {
      await api(`/inbox/${messageId}/read`, {});
      setMessages(prev => prev.map(m => (m.id === messageId ? {...m, read_at: m.read_at || new Date().toISOString()} : m)));
    } catch (e) {
      setError((e as Error).message || 'Could not mark message as read.');
    }
  }

  async function sendHostAnnouncement() {
    if (!detail || !announceSubject.trim() || !announceBody.trim()) return;
    await performRoleAction(
      'announce',
      {subject: announceSubject.trim(), body: announceBody.trim(), audience: announceAudience},
      'Announcement delivered to selected participants.',
    );
    setAnnounceSubject('');
    setAnnounceBody('');
  }

  if (booting) {
    return (
      <SafeAreaView style={styles.safe}>
        <View style={styles.center}>
          <ActivityIndicator size="large" color="#2e5d45" />
          <Text style={styles.muted}>Connecting to LocalHands…</Text>
        </View>
      </SafeAreaView>
    );
  }

  if (!user) {
    return (
      <SafeAreaView style={styles.safe}>
        <ScrollView contentContainerStyle={styles.authScroll}>
          <View style={styles.brandHeader}>
            <Text style={styles.kicker}>COMMUNITY COORDINATION</Text>
            <Text style={styles.brandTitle}>LocalHands</Text>
            <Text style={styles.subtitle}>Turn community goals into coordinated action.</Text>
          </View>

          <View style={styles.card}>
            <View style={styles.segment}>
              <Pressable
                accessibilityRole="tab"
                accessibilityState={{selected: authMode === 'login'}}
                style={[styles.segmentBtn, authMode === 'login' && styles.segmentBtnActive]}
                onPress={() => {
                  setAuthMode('login');
                  setError('');
                }}>
                <Text style={[styles.segmentText, authMode === 'login' && styles.segmentTextActive]}>Sign in</Text>
              </Pressable>
              <Pressable
                accessibilityRole="tab"
                accessibilityState={{selected: authMode === 'register'}}
                style={[styles.segmentBtn, authMode === 'register' && styles.segmentBtnActive]}
                onPress={() => {
                  setAuthMode('register');
                  setError('');
                }}>
                <Text style={[styles.segmentText, authMode === 'register' && styles.segmentTextActive]}>
                  Create account
                </Text>
              </Pressable>
            </View>

            {!!error && <Text style={styles.errorBox}>{error}</Text>}
            {!!notice && <Text style={styles.noticeBox}>{notice}</Text>}

            {authMode === 'register' && (
              <>
                <Text style={styles.fieldLabel}>Full name</Text>
                <TextInput
                  accessibilityLabel="Full name"
                  style={styles.input}
                  value={name}
                  onChangeText={setName}
                  placeholder="Alex Rivera"
                  autoCapitalize="words"
                />
              </>
            )}

            <Text style={styles.fieldLabel}>Email address</Text>
            <TextInput
              accessibilityLabel="Email address"
              style={styles.input}
              value={email}
              onChangeText={setEmail}
              placeholder="name@example.com"
              autoCapitalize="none"
              keyboardType="email-address"
            />

            <Text style={styles.fieldLabel}>Password</Text>
            <TextInput
              accessibilityLabel="Password"
              style={styles.input}
              value={password}
              onChangeText={setPassword}
              placeholder="Minimum 10 characters"
              secureTextEntry
            />

            {authMode === 'register' && (
              <>
                <Text style={styles.fieldLabel}>Confirm password</Text>
                <TextInput
                  accessibilityLabel="Confirm password"
                  style={styles.input}
                  value={confirmPassword}
                  onChangeText={setConfirmPassword}
                  placeholder="Re-enter password"
                  secureTextEntry
                />
              </>
            )}

            <Pressable
              accessibilityRole="button"
              accessibilityState={{disabled: busy}}
              disabled={busy}
              style={[styles.primaryBtn, busy && styles.disabledBtn]}
              onPress={() => void submitAuth()}>
              <Text style={styles.primaryBtnText}>
                {busy ? 'Please wait…' : authMode === 'login' ? 'Sign in' : 'Create account'}
              </Text>
            </Pressable>

            <Pressable
              accessibilityRole="button"
              style={styles.linkBtn}
              onPress={() => setShowServer(v => !v)}>
              <Text style={styles.linkText}>
                {showServer ? 'Hide API server settings' : 'Configure API server URL'}
              </Text>
            </Pressable>

            {showServer && (
              <View style={styles.serverBox}>
                <Text style={styles.fieldLabel}>LocalHands API URL</Text>
                <TextInput
                  accessibilityLabel="API server URL"
                  style={styles.input}
                  value={serverInput}
                  onChangeText={setServerInput}
                  placeholder="https://api.example.org"
                  autoCapitalize="none"
                  autoCorrect={false}
                />
                <Text style={styles.helperText}>
                  Leave empty on web same-origin, or enter the HTTPS backend URL for native mobile previews.
                </Text>
              </View>
            )}
          </View>
        </ScrollView>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safe}>
      <View style={styles.topbar}>
        <View>
          <Text style={styles.topbarBrand}>LocalHands</Text>
          <Text style={styles.topbarUser}>Signed in as {user.name}</Text>
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Sign out"
          style={styles.secondaryBtn}
          onPress={() => void signOut()}>
          <Text style={styles.secondaryBtnText}>Sign out</Text>
        </Pressable>
      </View>

      {!!error && (
        <View style={styles.bannerMargin}>
          <Text style={styles.errorBox}>{error}</Text>
        </View>
      )}
      {!!notice && (
        <View style={styles.bannerMargin}>
          <Text style={styles.noticeBox}>{notice}</Text>
        </View>
      )}

      {selectedId && detail ? (
        <ScrollView
          contentContainerStyle={styles.scrollBody}
          refreshControl={<RefreshControl refreshing={busy} onRefresh={() => void refreshActiveView()} />}>
          <Pressable
            accessibilityRole="button"
            style={styles.linkBtn}
            onPress={() => {
              setSelectedId(null);
              setDetail(null);
              setReadiness(null);
              setWaitlist(null);
            }}>
            <Text style={styles.linkText}>← Back to {tab === 'mine' ? 'My work' : 'Discover'}</Text>
          </Pressable>

          <View style={styles.card}>
            <Text style={styles.kicker}>
              {opportunityKind(detail).toUpperCase()} · {detail.category.toUpperCase()}
            </Text>
            <Text style={styles.detailTitle}>{detail.title}</Text>
            <Text style={styles.body}>{detail.goal}</Text>
            <Text style={styles.metaLine}>Host: {detail.host_name}</Text>
            <Text style={styles.metaLine}>When: {dateLabel(detail)}</Text>
            <Text style={styles.metaLine}>Where: {localityLabel(detail.location) || 'Location shared with participants'}</Text>
          </View>

          {readiness && (
            <View style={styles.card}>
              <Text style={styles.kicker}>MISSION CONTROL READINESS</Text>
              <Text style={styles.sectionTitle}>
                {readiness.blocker_count === 0
                  ? 'All tracked requirements covered'
                  : `${readiness.blocker_count} requirement(s) need help`}
              </Text>
              <View style={styles.metricsRow}>
                <View style={styles.metricTile}>
                  <Text style={styles.metricValue}>{readiness.coverage_percent}%</Text>
                  <Text style={styles.metricLabel}>Committed</Text>
                </View>
                <View style={styles.metricTile}>
                  <Text style={styles.metricValue}>{readiness.evidence_percent}%</Text>
                  <Text style={styles.metricLabel}>Verified</Text>
                </View>
              </View>
              {!!readiness.explanation && <Text style={styles.helperText}>{readiness.explanation}</Text>}
            </View>
          )}

          <View style={styles.card}>
            <Text style={styles.kicker}>VOLUNTEER ROLES & WAITLIST</Text>
            <Text style={styles.sectionTitle}>Ways to pitch in</Text>
            {detail.roles.map(role => {
              const mySignup = detail.role_signups?.find(s => s.role_id === role.id && s.status !== 'withdrawn');
              const wl = waitlist?.roles?.[role.id];
              const confirmedCount = detail.role_counts?.[role.id] ?? 0;
              const openPlaces = Math.max(0, role.slots - confirmedCount - (wl?.held_offers ?? 0));
              return (
                <View key={role.id} style={styles.subCard}>
                  <Text style={styles.roleTitle}>{role.title}</Text>
                  <Text style={styles.body}>{role.description}</Text>
                  <Text style={styles.metaLine}>
                    {confirmedCount} / {role.slots} filled · {hours(role.minutes)} · {openPlaces} open now
                  </Text>
                  {role.skills.length > 0 && (
                    <Text style={styles.helperText}>Skills: {role.skills.join(', ')}</Text>
                  )}
                  {(role.commitment_type ||
                    role.participation_mode ||
                    role.transit_notes ||
                    role.venue_access ||
                    role.equipment_provided ||
                    role.expense_policy) && (
                    <View style={styles.practicalBox}>
                      {(role.commitment_type && role.commitment_type !== 'unknown') ||
                      (role.participation_mode && role.participation_mode !== 'unknown') ? (
                        <Text style={styles.helperText}>
                          {[
                            role.commitment_type === 'one_off'
                              ? 'One-off session'
                              : role.commitment_type === 'recurring'
                                ? 'Recurring'
                                : '',
                            role.participation_mode === 'onsite'
                              ? 'On-site'
                              : role.participation_mode === 'remote'
                                ? 'Remote'
                                : role.participation_mode === 'hybrid'
                                  ? 'Hybrid'
                                  : '',
                          ]
                            .filter(Boolean)
                            .join(' · ')}
                        </Text>
                      ) : null}
                      {!!role.transit_notes && (
                        <Text style={styles.helperText}>Transit: {role.transit_notes}</Text>
                      )}
                      {!!role.venue_access && (
                        <Text style={styles.helperText}>Access: {role.venue_access}</Text>
                      )}
                      {!!role.equipment_provided && (
                        <Text style={styles.helperText}>Provided: {role.equipment_provided}</Text>
                      )}
                      {!!role.expense_policy && role.expense_policy !== 'unknown' && (
                        <Text style={styles.helperText}>
                          Cost:{' '}
                          {role.expense_policy === 'no_cost'
                            ? 'No cost'
                            : role.expense_policy === 'reimbursed'
                              ? 'Expenses reimbursed'
                              : 'Self-funded'}
                        </Text>
                      )}
                    </View>
                  )}

                  {mySignup ? (
                    <View style={styles.actionStack}>
                      <View style={styles.actionRow}>
                        <Text style={styles.statusPill}>Your status: {mySignup.status}</Text>
                        {['requested', 'confirmed'].includes(mySignup.status) && !detail.is_organizer && (
                          <Pressable
                            accessibilityRole="button"
                            disabled={busy}
                            style={styles.secondaryBtn}
                            onPress={() =>
                              void performRoleAction('withdraw_role', {role_id: role.id}, 'Participation withdrawn.')
                            }>
                            <Text style={styles.secondaryBtnText}>Withdraw</Text>
                          </Pressable>
                        )}
                      </View>
                      {mySignup.status === 'confirmed' && !!mySignup.private_code && (
                        <Text style={styles.noticeBox}>
                          Personal Arrival Station code: {mySignup.private_code}
                        </Text>
                      )}
                    </View>
                  ) : wl?.my_entry?.status === 'offered' ? (
                    <View style={styles.actionStack}>
                      <Text style={styles.noticeBox}>
                        Waitlist offer held for you. Accept only if you can commit to this time.
                      </Text>
                      <View style={styles.actionRow}>
                        <Pressable
                          accessibilityRole="button"
                          disabled={busy}
                          style={styles.primaryBtn}
                          onPress={() =>
                            void performWaitlistAction(
                              {
                                action: 'accept_offer',
                                role_id: role.id,
                                offer_id: wl.my_entry!.id,
                                availability_confirmed: true,
                              },
                              `Confirmed for ${role.title}.`,
                            )
                          }>
                          <Text style={styles.primaryBtnText}>Accept place</Text>
                        </Pressable>
                        <Pressable
                          accessibilityRole="button"
                          disabled={busy}
                          style={styles.secondaryBtn}
                          onPress={() =>
                            void performWaitlistAction(
                              {action: 'decline_offer', role_id: role.id, offer_id: wl.my_entry!.id},
                              'Offer declined cleanly.',
                            )
                          }>
                          <Text style={styles.secondaryBtnText}>Decline</Text>
                        </Pressable>
                      </View>
                    </View>
                  ) : wl?.my_entry?.status === 'waiting' ? (
                    <View style={styles.actionRow}>
                      <Text style={styles.statusPill}>Waitlist position #{wl.my_entry.position ?? '?'}</Text>
                      <Pressable
                        accessibilityRole="button"
                        disabled={busy}
                        style={styles.secondaryBtn}
                        onPress={() =>
                          void performWaitlistAction({action: 'leave', role_id: role.id}, 'Left role waitlist.')
                        }>
                        <Text style={styles.secondaryBtnText}>Leave waitlist</Text>
                      </Pressable>
                    </View>
                  ) : !detail.is_organizer && !detail.closed ? (
                    openPlaces > 0 ? (
                      <Pressable
                        accessibilityRole="button"
                        disabled={busy}
                        style={styles.primaryBtn}
                        onPress={() =>
                          void performRoleAction(
                            'request_role',
                            {role_id: role.id},
                            `Requested ${role.title}. Host confirmation creates commitment.`,
                          )
                        }>
                        <Text style={styles.primaryBtnText}>Request to volunteer</Text>
                      </Pressable>
                    ) : wl ? (
                      <Pressable
                        accessibilityRole="button"
                        disabled={busy}
                        style={styles.secondaryBtn}
                        onPress={() =>
                          void performWaitlistAction(
                            {action: 'join', role_id: role.id},
                            `Joined waitlist for ${role.title}.`,
                          )
                        }>
                        <Text style={styles.secondaryBtnText}>Join waitlist ({wl.waiting_count} queued)</Text>
                      </Pressable>
                    ) : null
                  ) : null}
                </View>
              );
            })}
          </View>

          {detail.is_organizer && detail.host && (
            <View style={styles.card}>
              <Text style={styles.kicker}>HOST COORDINATION</Text>
              <Text style={styles.sectionTitle}>Volunteer signups</Text>
              {detail.host.role_signups.length === 0 ? (
                <Text style={styles.helperText}>No volunteer requests yet.</Text>
              ) : (
                detail.host.role_signups.map(signup => (
                  <View key={signup.id} style={styles.subCard}>
                    <Text style={styles.roleTitle}>{signup.name}</Text>
                    <Text style={styles.metaLine}>Status: {signup.status}</Text>
                    {signup.status === 'requested' && (
                      <Pressable
                        accessibilityRole="button"
                        disabled={busy}
                        style={styles.primaryBtn}
                        onPress={() =>
                          void performRoleAction(
                            'confirm_role',
                            {signup_id: signup.id},
                            `Confirmed ${signup.name}.`,
                          )
                        }>
                        <Text style={styles.primaryBtnText}>Confirm place</Text>
                      </Pressable>
                    )}
                  </View>
                ))
              )}

              <Text style={[styles.sectionTitle, styles.sectionGap]}>Send in-app announcement</Text>
              <View style={styles.segment}>
                <Pressable
                  accessibilityRole="button"
                  style={[styles.segmentBtn, announceAudience === 'confirmed' && styles.segmentBtnActive]}
                  onPress={() => setAnnounceAudience('confirmed')}>
                  <Text
                    style={[styles.segmentText, announceAudience === 'confirmed' && styles.segmentTextActive]}>
                    Confirmed volunteers
                  </Text>
                </Pressable>
                <Pressable
                  accessibilityRole="button"
                  style={[styles.segmentBtn, announceAudience === 'everyone' && styles.segmentBtnActive]}
                  onPress={() => setAnnounceAudience('everyone')}>
                  <Text style={[styles.segmentText, announceAudience === 'everyone' && styles.segmentTextActive]}>
                    Everyone involved
                  </Text>
                </Pressable>
              </View>
              <TextInput
                accessibilityLabel="Announcement subject"
                style={styles.input}
                placeholder="Subject (e.g. Check-in table details)"
                value={announceSubject}
                onChangeText={setAnnounceSubject}
              />
              <TextInput
                accessibilityLabel="Announcement body"
                style={[styles.input, styles.multiline]}
                placeholder="Write a clear update for participants…"
                value={announceBody}
                onChangeText={setAnnounceBody}
                multiline
              />
              <Pressable
                accessibilityRole="button"
                disabled={busy || !announceSubject.trim() || !announceBody.trim()}
                style={[
                  styles.primaryBtn,
                  (busy || !announceSubject.trim() || !announceBody.trim()) && styles.disabledBtn,
                ]}
                onPress={() => void sendHostAnnouncement()}>
                <Text style={styles.primaryBtnText}>Send announcement</Text>
              </Pressable>
            </View>
          )}
        </ScrollView>
      ) : tab === 'discover' ? (
        <ScrollView
          contentContainerStyle={styles.scrollBody}
          refreshControl={<RefreshControl refreshing={busy} onRefresh={() => void refreshActiveView()} />}>
          <Text style={styles.kicker}>EXPLORE YOUR NEIGHBORHOOD</Text>
          <Text style={styles.pageTitle}>Turn ideas into shared action.</Text>

          <View style={styles.searchRow}>
            <TextInput
              accessibilityLabel="Search volunteer opportunities"
              style={[styles.input, styles.searchInput]}
              value={query}
              onChangeText={setQuery}
              placeholder="Search skills, events, or goals…"
              onSubmitEditing={() => void refreshActiveView()}
            />
            <Pressable
              accessibilityRole="button"
              style={styles.primaryBtn}
              onPress={() => void loadFeed(query, selectedCategory, currentFit).catch(e => setError((e as Error).message))}>
              <Text style={styles.primaryBtnText}>Search</Text>
            </Pressable>
          </View>

          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipRow}>
            {['', ...categories].map(cat => {
              const active = selectedCategory === cat;
              return (
                <Pressable
                  key={cat || 'all'}
                  accessibilityRole="button"
                  accessibilityState={{selected: active}}
                  style={[styles.chip, active && styles.chipActive]}
                  onPress={() => {
                    setSelectedCategory(cat);
                    void loadFeed(query, cat, currentFit).catch(e => setError((e as Error).message));
                  }}>
                  <Text style={[styles.chipText, active && styles.chipTextActive]}>{cat || 'All'}</Text>
                </Pressable>
              );
            })}
          </ScrollView>

          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipRow}>
            {(
              [
                {key: 'max45', label: '≤ 45m', value: fitMax45, set: setFitMax45},
                {key: 'oneOff', label: 'One-off', value: fitOneOff, set: setFitOneOff},
                {key: 'noCost', label: 'No cost', value: fitNoCost, set: setFitNoCost},
                {key: 'transit', label: 'Transit', value: fitTransit, set: setFitTransit},
              ] as const
            ).map(toggle => (
              <Pressable
                key={toggle.key}
                accessibilityRole="button"
                accessibilityState={{selected: toggle.value}}
                style={[styles.chip, toggle.value && styles.chipActive]}
                onPress={() => {
                  const nextVal = !toggle.value;
                  toggle.set(nextVal);
                  const nextFit = {...currentFit, [toggle.key]: nextVal};
                  void loadFeed(query, selectedCategory, nextFit).catch(e => setError((e as Error).message));
                }}>
                <Text style={[styles.chipText, toggle.value && styles.chipTextActive]}>{toggle.label}</Text>
              </Pressable>
            ))}
          </ScrollView>

          {opportunities.length === 0 ? (
            <View style={styles.card}>
              <Text style={styles.sectionTitle}>No matching opportunities</Text>
              <Text style={styles.helperText}>Try clearing filters or pull down to refresh.</Text>
            </View>
          ) : (
            opportunities.map(item => (
              <Pressable
                key={item.id}
                accessibilityRole="button"
                accessibilityLabel={`Open ${item.title}`}
                style={styles.card}
                onPress={() => void openOpportunity(item.id)}>
                <Text style={styles.kicker}>
                  {opportunityKind(item).toUpperCase()} · {item.category.toUpperCase()}
                </Text>
                <Text style={styles.cardTitle}>{item.title}</Text>
                <Text numberOfLines={2} style={styles.body}>
                  {item.goal}
                </Text>
                {!!item.fit_reasons?.length && (
                  <Text style={styles.fitSummary}>{item.fit_reasons.join(' · ')}</Text>
                )}
                <Text style={styles.metaLine}>
                  {dateLabel(item)} · {localityLabel(item.location) || 'Community'}
                </Text>
              </Pressable>
            ))
          )}
        </ScrollView>
      ) : tab === 'mine' ? (
        <ScrollView
          contentContainerStyle={styles.scrollBody}
          refreshControl={<RefreshControl refreshing={busy} onRefresh={() => void refreshActiveView()} />}>
          <Text style={styles.kicker}>YOUR INVOLVEMENT</Text>
          <Text style={styles.pageTitle}>My work & verified impact</Text>

          {impact && (
            <View style={styles.card}>
              <View style={styles.metricsRow}>
                <View style={styles.metricTile}>
                  <Text style={styles.metricValue}>{impact.events}</Text>
                  <Text style={styles.metricLabel}>Events</Text>
                </View>
                <View style={styles.metricTile}>
                  <Text style={styles.metricValue}>{hours(impact.minutes)}</Text>
                  <Text style={styles.metricLabel}>Verified hours</Text>
                </View>
                <View style={styles.metricTile}>
                  <Text style={styles.metricValue}>{impact.community_points}</Text>
                  <Text style={styles.metricLabel}>Points</Text>
                </View>
              </View>
            </View>
          )}

          {myProjects.length === 0 ? (
            <View style={styles.card}>
              <Text style={styles.sectionTitle}>No projects joined yet</Text>
              <Text style={styles.helperText}>Explore Discover to find an event or goal near you.</Text>
            </View>
          ) : (
            myProjects.map(project => (
              <Pressable
                key={project.id}
                accessibilityRole="button"
                accessibilityLabel={`Open ${project.title}`}
                style={styles.card}
                onPress={() => void openOpportunity(project.id)}>
                <Text style={styles.kicker}>{project.is_organizer ? 'HOSTING' : 'PARTICIPATING'}</Text>
                <Text style={styles.cardTitle}>{project.title}</Text>
                <Text numberOfLines={2} style={styles.body}>
                  {project.goal}
                </Text>
              </Pressable>
            ))
          )}
        </ScrollView>
      ) : (
        <ScrollView
          contentContainerStyle={styles.scrollBody}
          refreshControl={<RefreshControl refreshing={busy} onRefresh={() => void refreshActiveView()} />}>
          <Text style={styles.kicker}>INVITATIONS & UPDATES</Text>
          <Text style={styles.pageTitle}>Inbox & offers</Text>

          {roleInvites.length > 0 && (
            <View style={styles.card}>
              <Text style={styles.sectionTitle}>Role invitations requiring your consent</Text>
              {roleInvites.map(inv => (
                <View key={inv.id} style={styles.subCard}>
                  <Text style={styles.kicker}>{inv.rescue ? 'SHIFT RESCUE OFFER' : 'INVITATION'}</Text>
                  <Text style={styles.roleTitle}>
                    {inv.role.title} · {inv.opportunity.title}
                  </Text>
                  <Text style={styles.metaLine}>{hours(inv.role.minutes)}</Text>
                  <View style={styles.actionRow}>
                    <Pressable
                      accessibilityRole="button"
                      disabled={busy}
                      style={styles.primaryBtn}
                      onPress={() => void respondRoleInvite(inv, true)}>
                      <Text style={styles.primaryBtnText}>Accept role</Text>
                    </Pressable>
                    <Pressable
                      accessibilityRole="button"
                      disabled={busy}
                      style={styles.secondaryBtn}
                      onPress={() => void respondRoleInvite(inv, false)}>
                      <Text style={styles.secondaryBtnText}>Decline</Text>
                    </Pressable>
                  </View>
                </View>
              ))}
            </View>
          )}

          {messages.length === 0 ? (
            <View style={styles.card}>
              <Text style={styles.sectionTitle}>Inbox is clear</Text>
              <Text style={styles.helperText}>Host announcements and 24-hour reminders appear here.</Text>
            </View>
          ) : (
            messages.map(msg => (
              <Pressable
                key={msg.id}
                accessibilityRole="button"
                style={[styles.card, !msg.read_at && styles.unreadCard]}
                onPress={() => void markMessageRead(msg.id)}>
                <Text style={styles.kicker}>
                  {msg.project_title.toUpperCase()} {!msg.read_at ? '· UNREAD' : ''}
                </Text>
                <Text style={styles.roleTitle}>{msg.subject}</Text>
                <Text style={styles.body}>{msg.body}</Text>
                <Text style={styles.metaLine}>From {msg.sender_name}</Text>
              </Pressable>
            ))
          )}
        </ScrollView>
      )}

      <View style={styles.tabBar}>
        {TABS.map(item => {
          const active = tab === item.id;
          const badge = item.id === 'inbox' ? roleInvites.length + messages.filter(m => !m.read_at).length : 0;
          return (
            <Pressable
              key={item.id}
              accessibilityRole="tab"
              accessibilityState={{selected: active}}
              style={[styles.tabItem, active && styles.tabItemActive]}
              onPress={() => {
                setTab(item.id);
                setSelectedId(null);
                setDetail(null);
                setError('');
              }}>
              <Text style={[styles.tabLabel, active && styles.tabLabelActive]}>
                {item.label}
                {badge > 0 ? ` (${badge})` : ''}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {flex: 1, backgroundColor: '#f8f9f4'},
  center: {flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, padding: 24},
  authScroll: {padding: 20, paddingBottom: 40, gap: 16},
  brandHeader: {paddingVertical: 12, gap: 6},
  brandTitle: {fontSize: 32, fontWeight: '800', color: '#263f34'},
  subtitle: {fontSize: 15, color: '#5c725a', lineHeight: 22},
  topbar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#e3e8dc',
    backgroundColor: '#fcfdf9',
  },
  topbarBrand: {fontSize: 19, fontWeight: '800', color: '#2e5d45'},
  topbarUser: {fontSize: 12, color: '#6b7e68'},
  scrollBody: {padding: 16, paddingBottom: 32, gap: 14},
  bannerMargin: {paddingHorizontal: 16, paddingTop: 10},
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#e0e7d5',
    padding: 16,
    gap: 8,
  },
  unreadCard: {borderColor: '#4e8562', backgroundColor: '#f3f8ee'},
  subCard: {
    borderTopWidth: 1,
    borderTopColor: '#edf0e6',
    paddingTop: 12,
    marginTop: 6,
    gap: 6,
  },
  kicker: {fontSize: 10, fontWeight: '700', letterSpacing: 1.2, color: '#6b855e'},
  pageTitle: {fontSize: 24, fontWeight: '800', color: '#263f34', marginBottom: 4},
  detailTitle: {fontSize: 22, fontWeight: '800', color: '#263f34'},
  cardTitle: {fontSize: 17, fontWeight: '700', color: '#263f34'},
  sectionTitle: {fontSize: 16, fontWeight: '700', color: '#263f34'},
  sectionGap: {marginTop: 14},
  roleTitle: {fontSize: 15, fontWeight: '700', color: '#263f34'},
  body: {fontSize: 13, lineHeight: 20, color: '#45594c'},
  metaLine: {fontSize: 12, color: '#667b62'},
  helperText: {fontSize: 12, lineHeight: 18, color: '#70846c'},
  fitSummary: {fontSize: 11, fontWeight: '600', color: '#2e5d45'},
  practicalBox: {
    backgroundColor: '#f6f9f1',
    borderRadius: 8,
    padding: 8,
    gap: 2,
  },
  muted: {fontSize: 14, color: '#687b65'},
  fieldLabel: {fontSize: 12, fontWeight: '600', color: '#395542', marginTop: 4},
  input: {
    borderWidth: 1,
    borderColor: '#d7e2cb',
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    backgroundColor: '#ffffff',
    color: '#263f34',
    fontSize: 14,
  },
  multiline: {minHeight: 84, textAlignVertical: 'top'},
  searchRow: {flexDirection: 'row', gap: 8, alignItems: 'center'},
  searchInput: {flex: 1},
  chipRow: {gap: 8, paddingVertical: 4},
  chip: {
    borderWidth: 1,
    borderColor: '#dde5d2',
    backgroundColor: '#ffffff',
    borderRadius: 18,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  chipActive: {backgroundColor: '#e8f1dc', borderColor: '#6f9154'},
  chipText: {fontSize: 12, color: '#5c725a', fontWeight: '600'},
  chipTextActive: {color: '#2e5d45'},
  segment: {
    flexDirection: 'row',
    backgroundColor: '#f1f5ea',
    borderRadius: 8,
    padding: 4,
    gap: 4,
  },
  segmentBtn: {flex: 1, borderRadius: 6, paddingVertical: 8, alignItems: 'center'},
  segmentBtnActive: {backgroundColor: '#ffffff'},
  segmentText: {fontSize: 13, fontWeight: '600', color: '#677c64'},
  segmentTextActive: {color: '#2e5d45'},
  primaryBtn: {
    backgroundColor: '#2e5d45',
    borderRadius: 8,
    paddingHorizontal: 15,
    paddingVertical: 11,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primaryBtnText: {color: '#ffffff', fontSize: 13, fontWeight: '700'},
  secondaryBtn: {
    backgroundColor: '#f2f6eb',
    borderWidth: 1,
    borderColor: '#cad9bb',
    borderRadius: 8,
    paddingHorizontal: 13,
    paddingVertical: 9,
    alignItems: 'center',
    justifyContent: 'center',
  },
  secondaryBtnText: {color: '#2e5d45', fontSize: 12, fontWeight: '700'},
  disabledBtn: {opacity: 0.5},
  linkBtn: {paddingVertical: 6},
  linkText: {color: '#2e5d45', fontSize: 13, fontWeight: '600'},
  serverBox: {marginTop: 6, paddingTop: 10, borderTopWidth: 1, borderTopColor: '#e5ecdc', gap: 6},
  errorBox: {
    backgroundColor: '#fcf1ea',
    borderWidth: 1,
    borderColor: '#e6c5b5',
    color: '#8f3a25',
    borderRadius: 8,
    padding: 10,
    fontSize: 12,
  },
  noticeBox: {
    backgroundColor: '#edf5e4',
    borderWidth: 1,
    borderColor: '#c3d9b1',
    color: '#254f38',
    borderRadius: 8,
    padding: 10,
    fontSize: 12,
  },
  metricsRow: {flexDirection: 'row', gap: 10, marginTop: 4},
  metricTile: {
    flex: 1,
    backgroundColor: '#f4f8ee',
    borderRadius: 8,
    padding: 10,
    alignItems: 'center',
  },
  metricValue: {fontSize: 18, fontWeight: '800', color: '#2e5d45'},
  metricLabel: {fontSize: 11, color: '#61765f'},
  actionRow: {flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 10, marginTop: 6},
  actionStack: {gap: 8, marginTop: 6},
  statusPill: {
    backgroundColor: '#e9f0df',
    color: '#2e5d45',
    fontSize: 12,
    fontWeight: '700',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 6,
  },
  tabBar: {
    flexDirection: 'row',
    borderTopWidth: 1,
    borderTopColor: '#e1e8d6',
    backgroundColor: '#fcfdf9',
    paddingHorizontal: 8,
    paddingVertical: 8,
    gap: 6,
  },
  tabItem: {flex: 1, borderRadius: 8, paddingVertical: 10, alignItems: 'center'},
  tabItemActive: {backgroundColor: '#e1ebd5'},
  tabLabel: {fontSize: 12, fontWeight: '600', color: '#6a7f67'},
  tabLabelActive: {color: '#234a35', fontWeight: '700'},
});
