CREATE TABLE `conversation_reviews` (
	`id` text PRIMARY KEY NOT NULL,
	`suite` text NOT NULL,
	`reviewer` text NOT NULL,
	`case_index` integer NOT NULL,
	`rating` text NOT NULL,
	`note` text NOT NULL,
	`updated` integer NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX `review_by_case` ON `conversation_reviews` (`suite`,`reviewer`,`case_index`);