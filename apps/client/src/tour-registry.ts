export type TourPage = 'discover' | 'map' | 'priorities' | 'mine' | 'inbox' | 'impact' | 'planner' | 'settings' | 'saved' | 'equipment' | 'ideas' | 'people' | 'results' | 'schedule' | 'hours' | 'leaders' | 'badges';
export type TourStep = {
  id: string;
  chapter: string;
  title: string;
  body: string;
  anchor: string;
  intent?: string;
  success?: string;
  practiceOnly?: boolean;
};
export type TourDefinition = {
  id: string;
  title: string;
  audience: string;
  minutes: string;
  description: string;
  steps: TourStep[];
};

const step = (id: string, chapter: string, title: string, body: string, anchor: string, intent?: string, success?: string, practiceOnly = false): TourStep =>
  ({id, chapter, title, body, anchor, intent, success, practiceOnly});
const nav = (page: TourPage, chapter: string, title: string, body: string, id: string = page) =>
  step(id, chapter, title, body, 'nav-' + page, undefined, 'page:' + page);

export const TOUR_VERSION = 3;
export const replacementExplanation = 'LocalHands filters for opted-in volunteers with the right skills, enough time, and no known schedule conflicts. Its OR-Tools CP-SAT solver tries to fill as many openings as possible, then improve fit while keeping confirmed volunteers in place. The host chooses whom to invite, and the volunteer decides whether to accept.';

export const tours: TourDefinition[] = [
  {
    id:'core', title:'Show me around', audience:'Everyone', minutes:'8–10',
    description:'Get to know LocalHands. Follow the arrows through discovery, community needs, volunteering, your schedule, and the tools that bring people together.',
    steps:[
      nav('discover','Discover','Open Discover','Discover is where you look for ways to help. Browse scheduled events, ongoing community goals, and smaller requests you can fit into an afternoon.'),
      step('filters','Discover','Try the opportunity search','Search for a cause, a skill, or an activity such as gardening. Use the results to find projects where your time and interests fit what the organizer needs.','discover-search','page:discover'),
      nav('map','Resource map','Open the Resource map','Use the Resource map to see where local organizations need volunteers or supplies. The list view lets you read the same requests without using the map.'),
      step('map-request','Resource map','Open a request in the list','Open a request to see what’s needed, where to go, and when the organizer confirmed the details. Check that the location and timing work for you before offering help.','resource-map-request','page:map','map-detail'),
      nav('priorities','Community','Open Community','Community shows the issues neighbors care about and the results local groups have shared. Start here when you want to understand what matters in your area.','community'),
      step('ideas','Community','Open Ideas & poll','In Ideas & poll, neighbors can propose improvements and show which needs matter most to them. Organizers can use that input to decide what to work on next.','subnav-ideas','page:priorities','page:ideas'),
      nav('mine','My work','Open My work','My work is where you follow up after offering to help. Check whether a host has confirmed your place, see what you’ve joined, or reopen an activity you organize.','my-work'),
      step('schedule','My work','Open My schedule','My schedule puts confirmed commitments together so you can see what’s coming up. Export them to your calendar to plan around the rest of your week.','my-work-schedule','page:mine','page:schedule'),
      nav('inbox','Inbox & impact','Open the Inbox','Inbox is where a host can ask you to take a role or tell you that plans have changed. Check it for the information you need before a shift.'),
      nav('impact','Inbox & impact','Open Impact','Impact shows the hours and contributions hosts have verified. It also shows how that work counts toward badges.'),
      step('hours','Inbox & impact','Open your Service Passport','The Service Passport keeps verified work in one place. Use it when you need a printable record for a school, program, or community group.','impact-passport','page:impact','page:hours'),
      nav('leaders','Inbox & impact','Open the Leaderboard','The Leaderboard gives people who opt in a way to see community participation locally and across LocalHands. You can control whether your name appears in Settings.'),
      nav('planner','Planning & settings','Open Task planner','Use Task planner to break a goal into work people can take on. For example, secure a venue before assigning setup. The planner suggests matches based on skills and capacity for the organizer to review.'),
      step('return','Planning & settings','Return to the community workspace','Return to the community workspace to find your profile and privacy preferences. You can open Task planner again from the main menu.','planner-return','page:planner','community-view'),
      nav('settings','Planning & settings','Open Settings','Use Settings to decide what neighbors can see about you, which reminders you receive, and whether you appear on rankings. Share only the information that feels useful to you.'),
      step('privacy','Planning & settings','Find Tours again','You can replay this tour from Settings or the Tours button in the header. Finish the tour to choose what you want to explore next.','settings-tours','page:settings'),
    ],
  },
  {
    id:'volunteer', title:'Find & Give Help', audience:'Volunteers', minutes:'3–4',
    description:'Find and save a good fit, review a role or supply request, and see how verified service and connections work.',
    steps:[
      step('search','Find help','Search for opportunities','Try a cause such as education or a skill such as carpentry. Search helps you find work you’d enjoy alongside the amount of time you can give.','discover-search','page:discover'),
      step('open','Find help','Open an opportunity','Open a listing that looks interesting. Its overview tells you what the group wants to accomplish, where the work happens, and what to check before helping.','opportunity-card','page:discover','detail'),
      step('save','Find help','Find the Save button','Use Save when you want to compare an activity with your other options or look at it again later. You can return to it before deciding whether to volunteer.','opportunity-save','visit:overview'),
      step('role','Offer help','Open Roles','Roles break the project into specific jobs. Compare open places, time commitments, and requirements so you know what you’d be agreeing to.','opportunity-roles','visit:overview','tab:roles'),
      step('request','Offer help','Find Request this role','Request this role tells the host you’d like to help. The host can confirm you after reviewing the request. The Guided Demo lets you try both sides of that exchange.','opportunity-apply','visit:roles'),
      step('supplies','Offer help','Open Supplies','Supplies lists what the project can use, including quantities and handoff details. The host records received goods so the team can plan with what it actually has.','opportunity-supplies','visit:roles','tab:supplies'),
      step('passport','Your service','Open My hours','My hours opens your Service Passport. When organizers verify your time, you can see it here and export a record of the work you completed.','my-work-hours','page:mine','page:hours'),
      step('people','Your community','Open People','Use People to connect with neighbors who agree to connect with you. Crews can coordinate which activities to try together while each person decides which role to request.','subnav-people','page:priorities','page:people'),
    ],
  },
  {
    id:'organizer', title:'Host & Coordinate', audience:'Organizers', minutes:'4–5',
    description:'Open the event editor, then see where hosts recruit, confirm attendance and hours, share updates, and review outcomes.',
    steps:[
      step('open','Plan an activity','Open Host something good','Open the event editor to see how a community idea becomes something other people can join. This tour gives you a look at the form before anything is published.','host-something-good','page:mine','modal:create'),
      step('basics','Plan an activity','Find the event or goal details','Explain who will benefit and what you want to accomplish. For an event, include the time and time zone so volunteers can decide whether they can attend.','host-basics','create'),
      step('help','Plan an activity','Find the Roles and supplies section','Turn your plan into requests people can act on. List the roles, how many people each one needs, and any supplies the team can use.','host-help','editor:help'),
      step('host','Run an activity','Find volunteer suggestions','Use Find volunteers when a role still needs people. Review suggested neighbors, then decide who to invite. The invitation gives each neighbor a chance to accept the work.','recruitment-search','hosted:host'),
      step('attendance','Run an activity','Find attendance and hours','The roster lets hosts check who showed up and verify how long they helped. Once the host records the actual time, the volunteer can use it in their Service Passport.','host-attendance','hosted:host'),
      step('announcements','Run an activity','Find in-app announcements','Send an in-app announcement when plans change or a team needs instructions. Use the audience choices to reach the volunteers who need the update.','host-announcement','hosted:host'),
      step('mission','Review results','Open Mission Control','Mission Control shows whether the activity has the people and supplies to go ahead. Review open requests here before telling volunteers that the plan is ready.','opportunity-mission','hosted:host','tab:mission'),
      step('outcome','Review results','Find the outcome review','Use the outcome review to record what the team actually achieved. Confirm the evidence first, then choose what to share with the community.','outcome-review','hosted:mission'),
    ],
  },
  {
    id:'advanced', title:'Advanced Community Tools', audience:'Curious users & organizers', minutes:'5–6',
    description:'Explore matching, cancellation recovery, Skill Missions, donation transport, equipment lending, and kits.',
    steps:[
      nav('planner','Matching','Open Task planner','Open Task planner to see how skills, time, and prerequisites inform matching. A recommendation gives an organizer a starting point for deciding whom to invite.'),
      step('return','Matching','Back to community','Return to the workspace for a practice example. You’ll look at what an organizer can do when a confirmed volunteer cancels.','planner-return','page:planner','community-view'),
      step('recovery','Recovery','Open the Hosting panel','Open the fictional garden’s hosting panel. If a volunteer cancels, the organizer can work on that vacancy while keeping the rest of the team’s confirmed places.','opportunity-host','scenario:recovery','tab:host',true),
      step('replacement','Recovery','How LocalHands finds replacements',replacementExplanation,'recruitment-search','recovery:host',undefined,true),
      step('skills','Skill Missions','Open the fictional Skill Mission’s Roles','A Skill Mission asks for a defined piece of work, such as a flyer. Open Roles to see what the organization needs and how a confirmed volunteer submits it for private review.','opportunity-roles','mission:overview','tab:roles',true),
      step('delivery','Supplies & equipment','Find donation transport','Donation transport lets organizations coordinate goods that need a ride. The host can follow the handoff from a driver’s invitation to pickup, drop-off, and confirmed receipt.','host-transport','scenario:delivery',undefined,true),
      step('equipment','Supplies & equipment','Explore Equipment library','The Equipment library helps organizers borrow items their group only needs temporarily. Check when an item is available and what the lender expects when you return it.','equipment-heading','page:equipment'),
      step('kits','Supplies & equipment','Open Combine items','Open Combine items to see how multiple supplies come together to make a kit. The team can compare what has been offered, what has arrived, and how many complete kits it can prepare.','combine-items','scenario:contribution','combine-items',true),
    ],
  },
];

const aliases: Record<string, string> = {
  map:'volunteer', friends:'volunteer', passport:'volunteer',
  create:'organizer', mission:'organizer', partners:'organizer',
  matching:'advanced', recovery:'advanced', skills:'advanced', kits:'advanced', transport:'advanced',
  community:'core', account:'core',
};

export function tourById(id: string) {
  return tours.find(tour => tour.id === (Object.hasOwn(aliases, id) ? aliases[id] : id)) ?? tours[0];
}

export function progressKey(practice: boolean, actor: string) {
  return 'localhands.tours.v' + TOUR_VERSION + '.' + (practice ? 'sandbox.' : 'real.') + actor;
}
